from uuid import UUID

from sqlalchemy import BigInteger, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from common.models import Base, CreateAtMixin


class ComplianceEvent(Base, CreateAtMixin):
    """AI 回答合规红线命中留痕（与 init SQL 对齐）。

    message_id 可空：interrupt 流程没有可归属的最终消息，但文本已经流出，
    留痕照样要记，方便事后审计。
    """

    __tablename__ = "compliance_events"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"))
    thread_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True))
    message_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    matched_rules: Mapped[list[str]] = mapped_column(ARRAY(Text))
    answer_snippet: Mapped[str] = mapped_column(Text)
