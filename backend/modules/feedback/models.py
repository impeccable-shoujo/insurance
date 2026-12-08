from uuid import UUID

from sqlalchemy import BigInteger, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from common.models import Base, CreateAtMixin


class AnswerFeedback(Base, CreateAtMixin):
    """用户对 AI 回答的评价。

    与 init SQL 对齐：
    - message_id 非空：前端只对能拿到 ID 的消息开放反馈入口，
      避免了 Postgres 里 NULL 不参与唯一约束导致的重复提交问题；
    - (user_id, thread_id, message_id) 唯一：同一回答一票，重复提交视为改评。
    """

    __tablename__ = "answer_feedback"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"))
    thread_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True))
    message_id: Mapped[str] = mapped_column(String(64))
    rating: Mapped[str] = mapped_column(String(10))
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    message_snippet: Mapped[str | None] = mapped_column(Text, nullable=True)
