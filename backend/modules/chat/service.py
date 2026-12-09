import asyncio
import json
import uuid
from collections.abc import AsyncIterator
from uuid import UUID

from fastapi.sse import ServerSentEvent
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.graph.state import CompiledStateGraph
from langgraph.stream import CustomTransformer
from langgraph.types import Command
from sqlalchemy.ext.asyncio import AsyncSession

from agents.compliance import detect
from agents.schemas import AdditionalInfo, InsuranceAgentContext
from core.logging import get_logger
from infra.database import AsyncSessionFactory
from modules.chat.models import ComplianceEvent
from modules.chat.schemas import ChatRequest
from modules.chat_thread.exceptions import ChatThreadNotFoundError
from modules.chat_thread.repository import ChatThreadRepository

logger = get_logger(__name__)

STREAM_ERROR_MESSAGE = "模型服务暂时不可用，请稍后重试。"


def _last_ai_message_id(messages: list) -> str | None:
    for message in reversed(messages):
        if isinstance(message, AIMessage) and message.id:
            return str(message.id)
    return None


class ChatService:
    def __init__(self, session: AsyncSession, agent: CompiledStateGraph):
        self.repository = ChatThreadRepository(session)
        self.agent = agent

    async def validate_thread(self, user_id: int, thread_id: UUID) -> None:
        if await self.repository.find_owned(thread_id, user_id) is None:
            raise ChatThreadNotFoundError

    async def stream_chat(
        self,
        user_id: int,
        request: ChatRequest,
    ) -> AsyncIterator[ServerSentEvent]:
        if await self.repository.find_owned(request.thread_id, user_id) is None:
            raise ChatThreadNotFoundError

        context = InsuranceAgentContext(user_id=user_id)
        if request.decision:
            agent_input = Command(resume=request.decision)
        else:
            agent_input = {"messages": [HumanMessage(content=request.message or "")]}
        config = {"configurable": {"thread_id": str(request.thread_id)}}

        stream = await self.agent.astream_events(
            agent_input,
            config,
            version="v3",
            context=context,
            transformers=[CustomTransformer],
        )

        final_message_id: str | None = None
        message_id: str | None = None
        additional_info: AdditionalInfo = {}
        answer_text = ""

        try:
            async for event in stream:
                method = event["method"]

                if method == "messages":
                    params = event["params"]
                    data = params["data"][0]
                    if not params.get("namespace") and not isinstance(data, AIMessage):
                        continue

                    if isinstance(data, AIMessage):
                        answer_text += data.text
                        yield ServerSentEvent(data=data.text, event="message")
                    elif data.get("delta") and data["delta"].get("text"):
                        answer_text += data["delta"]["text"]
                        yield ServerSentEvent(data=data["delta"]["text"], event="message")
                    elif data.get("event") == "message-start" and data.get("id"):
                        final_message_id = data["id"]

                elif method == "custom":
                    data = event["params"]["data"]
                    if isinstance(data, dict) and data.get("type") == "additional_info":
                        # 同一轮里可能多次查条款，合并而不是覆盖，否则只保留最后一组引用
                        additional_info.update(data.get("data", {}))
                        yield ServerSentEvent(data=additional_info, event="additional_info")

            interrupts = await stream.interrupts()
            for item in interrupts:
                yield ServerSentEvent(data=item.value, event="interrupt")

            if not interrupts:
                message_id = await self._resolve_message_id(config, final_message_id)
                if additional_info and message_id:
                    await self.agent.aupdate_state(
                        config, {"additional_info": {message_id: additional_info}}
                    )
        except asyncio.CancelledError:
            # 客户端断开：让取消继续向上传播，不当作业务错误
            raise
        except Exception:
            logger.exception("chat stream failed", thread_id=str(request.thread_id))
            yield ServerSentEvent(data=STREAM_ERROR_MESSAGE, event="error")

        # 合规红线检测：流式已出的内容收不回，定位是"提示 + 留痕"。
        # 命中即发 compliance_warning 事件（前端渲染提示条）并写留痕表；
        # 不重写正文。interrupt/error 场景文本同样已流出，也要检测。
        matched_rules = detect(answer_text)
        if matched_rules:
            yield ServerSentEvent(
                data=json.dumps({"rules": matched_rules}, ensure_ascii=False),
                event="compliance_warning",
            )
            await self._log_compliance_event(user_id, request.thread_id, message_id, matched_rules, answer_text)

        # done 携带最终 AI 消息 ID：前端用它给回答绑定反馈（点赞/点踩）。
        # interrupt 流程没有可评价的最终消息，message_id 为 null。
        yield ServerSentEvent(
            data=json.dumps({"message_id": message_id}, ensure_ascii=False), event="done"
        )

    async def _log_compliance_event(
        self,
        user_id: int,
        thread_id: UUID,
        message_id: str | None,
        matched_rules: list[str],
        answer_text: str,
    ) -> None:
        """留痕写库失败只记日志，不影响回答已完成的正常收尾。"""
        try:
            async with AsyncSessionFactory() as session:
                session.add(
                    ComplianceEvent(
                        id=uuid.uuid4(),
                        user_id=user_id,
                        thread_id=thread_id,
                        message_id=message_id,
                        matched_rules=matched_rules,
                        answer_snippet=answer_text,
                    )
                )
                await session.commit()
        except Exception:
            logger.exception(
                "compliance event persist failed",
                thread_id=str(thread_id),
                rules=matched_rules,
            )

    async def _resolve_message_id(self, config: dict, fallback: str | None) -> str | None:
        """确定引用要挂在哪条 AI 消息上。

        流式事件里的 message-start 可能来自嵌套子图（namespace 非空），不一定等于
        最终展示给用户的那条；以「状态里的最后一条 AIMessage」为准，取不到再退回事件。
        """
        try:
            snapshot = await self.agent.aget_state(config)
        except Exception:
            logger.warning("read state failed, fallback to stream event message id")
            return fallback
        return _last_ai_message_id(snapshot.values.get("messages", [])) or fallback
