from uuid import UUID

from langchain_core.messages import AIMessage, HumanMessage
from langgraph.graph.state import CompiledStateGraph
from sqlalchemy.ext.asyncio import AsyncSession

from core.logging import get_logger
from modules.chat_thread.exceptions import ChatThreadNotFoundError
from modules.chat_thread.models import ChatThread
from modules.chat_thread.repository import ChatThreadRepository
from modules.chat_thread.schemas import ChatHistoryResponse, ChatMessageResponse

logger = get_logger(__name__)


class ChatThreadService:
    def __init__(self, session: AsyncSession, agent: CompiledStateGraph):
        self.session = session
        self.agent = agent
        self.repository = ChatThreadRepository(session)

    async def add(self, user_id: int, title: str) -> ChatThread:
        chat_thread = ChatThread(user_id=user_id, title=title)
        await self.repository.add(chat_thread)
        await self.session.flush()
        await self.session.refresh(chat_thread)
        await self.session.commit()
        return chat_thread

    async def list_by_user(self, user_id: int) -> list[ChatThread]:
        return await self.repository.list_by_user(user_id)

    async def rename(self, thread_id: UUID, user_id: int, title: str) -> ChatThread:
        thread = await self.repository.find_owned(thread_id, user_id)
        if thread is None:
            raise ChatThreadNotFoundError
        thread.title = title
        await self.session.flush()
        # 未 refresh 时 updated_at 仍是旧值，序列化会在 session 关闭后读到过期属性
        await self.session.refresh(thread)
        await self.session.commit()
        return thread

    async def get_history(self, thread_id: UUID, user_id: int) -> ChatHistoryResponse:
        if await self.repository.find_owned(thread_id, user_id) is None:
            raise ChatThreadNotFoundError

        config = {"configurable": {"thread_id": str(thread_id)}}
        snapshot = await self.agent.aget_state(config)
        additional_infos = snapshot.values.get("additional_info", {})

        messages = []
        for message in snapshot.values.get("messages", []):
            if isinstance(message, HumanMessage):
                role = "user"
            elif isinstance(message, AIMessage):
                role = "assistant"
            else:
                continue
            if message.text:
                messages.append(
                    ChatMessageResponse(
                        role=role,
                        content=message.text,
                        id=message.id,
                        additional_info=additional_infos.get(message.id),
                    )
                )

        interrupts = None
        if hasattr(snapshot, "interrupts") and snapshot.interrupts:
            interrupts = snapshot.interrupts
        elif hasattr(snapshot, "tasks") and snapshot.tasks:
            for task in snapshot.tasks:
                if hasattr(task, "interrupts") and task.interrupts:
                    interrupts = task.interrupts
                    break

        if interrupts and len(interrupts) > 1:
            # 目前前端一次只渲染一个确认卡片；多个中断并存时只回第一个，
            # 这里显式记一笔，避免以后排查时以为是数据丢了。
            logger.warning(
                "multiple interrupts found, only the first is returned",
                thread_id=str(thread_id),
                count=len(interrupts),
            )

        return ChatHistoryResponse(
            thread_id=thread_id,
            messages=messages,
            interrupt=interrupts[0].value if interrupts else None,
        )

    async def delete(self, thread_id: UUID, user_id: int) -> None:
        thread = await self.repository.find_owned(thread_id, user_id)
        if thread is None:
            raise ChatThreadNotFoundError
        await self.agent.checkpointer.adelete_thread(str(thread_id))
        await self.repository.delete(thread)
        await self.session.commit()
