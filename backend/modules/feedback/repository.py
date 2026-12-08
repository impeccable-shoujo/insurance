from uuid import UUID, uuid4

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from modules.feedback.models import AnswerFeedback


class FeedbackRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def find_by_message(
        self, user_id: int, thread_id: UUID, message_id: str
    ) -> AnswerFeedback | None:
        result = await self.session.execute(
            select(AnswerFeedback).where(
                AnswerFeedback.user_id == user_id,
                AnswerFeedback.thread_id == thread_id,
                AnswerFeedback.message_id == message_id,
            )
        )
        return result.scalar_one_or_none()

    async def list_by_thread(self, user_id: int, thread_id: UUID) -> list[AnswerFeedback]:
        result = await self.session.execute(
            select(AnswerFeedback)
            .where(AnswerFeedback.user_id == user_id, AnswerFeedback.thread_id == thread_id)
            .order_by(AnswerFeedback.created_at.desc())
        )
        return list(result.scalars().all())

    async def stats(self, user_id: int, days: int) -> dict:
        """按用户聚合近 N 天的赞/踩计数与差评原因。

        评测脚本直接消费：up/down 用于算好评率，reasons 是差评原因抽样。
        """
        since = func.now() - func.make_interval(0, 0, 0, days)
        condition = (AnswerFeedback.user_id == user_id) & (AnswerFeedback.created_at >= since)

        counts = await self.session.execute(
            select(AnswerFeedback.rating, func.count()).where(condition).group_by(AnswerFeedback.rating)
        )
        rating_counts = {rating: count for rating, count in counts.all()}

        reasons = await self.session.scalars(
            select(AnswerFeedback.reason)
            .where(condition, AnswerFeedback.rating == "down", AnswerFeedback.reason.isnot(None))
            .order_by(AnswerFeedback.created_at.desc())
            .limit(50)
        )
        return {
            "up": rating_counts.get("up", 0),
            "down": rating_counts.get("down", 0),
            "reasons": list(reasons.all()),
        }

    def add(self, feedback: AnswerFeedback) -> None:
        self.session.add(feedback)

    async def delete_by_message(self, user_id: int, thread_id: UUID, message_id: str) -> None:
        await self.session.execute(
            delete(AnswerFeedback).where(
                AnswerFeedback.user_id == user_id,
                AnswerFeedback.thread_id == thread_id,
                AnswerFeedback.message_id == message_id,
            )
        )


def new_feedback_id() -> UUID:
    return uuid4()
