from datetime import timedelta
from uuid import UUID, uuid4

from langchain_core.messages import AIMessage
from langgraph.graph.state import CompiledStateGraph
from sqlalchemy.ext.asyncio import AsyncSession

from core.exceptions import BadRequestError
from modules.chat_thread.exceptions import ChatThreadNotFoundError
from modules.chat_thread.repository import ChatThreadRepository
from modules.feedback.exceptions import FeedbackMessageNotFoundError
from modules.feedback.models import AnswerFeedback
from modules.feedback.repository import FeedbackRepository
from modules.feedback.schemas import RATINGS, FeedbackCreate, FeedbackDelete

SNIPPET_LENGTH = 500
DEFAULT_STATS_DAYS = 30
MAX_STATS_DAYS = 365


class FeedbackService:
    def __init__(self, session: AsyncSession, agent: CompiledStateGraph) -> None:
        self.session = session
        self.agent = agent
        self.repository = FeedbackRepository(session)
        self.threads = ChatThreadRepository(session)

    async def submit(self, user_id: int, data: FeedbackCreate) -> AnswerFeedback:
        if data.rating not in RATINGS:
            raise BadRequestError("rating 只能是 up 或 down")
        await self._ensure_thread_owned(user_id, data.thread_id)

        existing = await self.repository.find_by_message(
            user_id, data.thread_id, data.message_id
        )
        if existing is not None:
            # 同一回答只有一票：重复提交视为改评；消息可能已随 Checkpointer
            # 清理，改评时不强求重新解析快照，保留首次提交的 snippet。
            existing.rating = data.rating
            existing.reason = data.reason
            await self.session.commit()
            await self.session.refresh(existing)
            return existing

        snippet = await self._resolve_snippet(data.thread_id, data.message_id)
        feedback = AnswerFeedback(
            id=uuid4(),
            user_id=user_id,
            thread_id=data.thread_id,
            message_id=data.message_id,
            rating=data.rating,
            reason=data.reason,
            message_snippet=snippet,
        )
        self.repository.add(feedback)
        await self.session.commit()
        await self.session.refresh(feedback)
        return feedback

    async def list_for_thread(self, user_id: int, thread_id: UUID) -> list[AnswerFeedback]:
        await self._ensure_thread_owned(user_id, thread_id)
        return await self.repository.list_by_thread(user_id, thread_id)

    async def delete(self, user_id: int, data: FeedbackDelete) -> None:
        """撤销评价。幂等：没有评价时静默返回，前端撤销不因并发而报错。"""
        await self._ensure_thread_owned(user_id, data.thread_id)
        await self.repository.delete_by_message(user_id, data.thread_id, data.message_id)
        await self.session.commit()

    async def stats(self, user_id: int, days: int | None) -> dict:
        window = days if days is not None else DEFAULT_STATS_DAYS
        if not 1 <= window <= MAX_STATS_DAYS:
            raise BadRequestError(f"days 必须在 1-{MAX_STATS_DAYS} 之间")
        return await self.repository.stats(user_id, window)

    async def _ensure_thread_owned(self, user_id: int, thread_id: UUID) -> None:
        if await self.threads.find_owned(thread_id, user_id) is None:
            raise ChatThreadNotFoundError

    async def _resolve_snippet(self, thread_id: UUID, message_id: str) -> str | None:
        """从 Checkpointer 取被评价回答的正文快照。

        冗余存 500 字是为了让反馈表脱离 Checkpointer 也能做评测复盘。
        找不到消息说明 message_id 是编造的，直接拒绝。
        """
        config = {"configurable": {"thread_id": str(thread_id)}}
        snapshot = await self.agent.aget_state(config)
        for message in snapshot.values.get("messages", []):
            if isinstance(message, AIMessage) and message.id == message_id:
                text = (message.text or "").strip()
                return text[:SNIPPET_LENGTH] or None
        raise FeedbackMessageNotFoundError
