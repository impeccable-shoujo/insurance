from collections.abc import AsyncIterator
from uuid import UUID

from fastapi.sse import ServerSentEvent
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.graph.state import CompiledStateGraph
from langgraph.stream import CustomTransformer
from langgraph.types import Command
from sqlalchemy.ext.asyncio import AsyncSession

from agents.schemas import AdditionalInfo, InsuranceAgentContext
from modules.chat.schemas import ChatRequest
from modules.chat_thread.exceptions import ChatThreadNotFoundError
from modules.chat_thread.repository import ChatThreadRepository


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
        additional_info: AdditionalInfo = {}

        async for event in stream:
            method = event["method"]

            if method == "messages":
                params = event["params"]
                data = params["data"][0]
                if not params.get("namespace") and not isinstance(data, AIMessage):
                    continue

                if isinstance(data, AIMessage):
                    yield ServerSentEvent(data=data.text, event="message")
                elif data.get("delta") and data["delta"].get("text"):
                    yield ServerSentEvent(data=data["delta"]["text"], event="message")
                elif data.get("event") == "message-start" and data.get("id"):
                    final_message_id = data["id"]

            elif method == "custom":
                data = event["params"]["data"]
                if isinstance(data, dict) and data.get("type") == "additional_info":
                    additional_info = data.get("data", {})
                    yield ServerSentEvent(data=additional_info, event="additional_info")

        interrupts = await stream.interrupts()
        for item in interrupts:
            yield ServerSentEvent(data=item.value, event="interrupt")

        if final_message_id and additional_info and not interrupts:
            await self.agent.aupdate_state(
                config, {"additional_info": {final_message_id: additional_info}}
            )

        yield ServerSentEvent(data="[DONE]", event="done")
