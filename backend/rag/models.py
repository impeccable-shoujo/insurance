from uuid import UUID

from sqlalchemy import ARRAY, BigInteger, Index, String, Text
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from common.models import Base, CreateAtMixin, UpdateAtMixin


class ParentChunk(Base, CreateAtMixin):
    """父知识块：保存完整条款章节，用于给 LLM 提供上下文与展示检索来源。"""

    __tablename__ = "parent_chunks"
    __table_args__ = (Index("idx_parent_chunks_product", "product_id"),)

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    product_id: Mapped[int] = mapped_column(BigInteger)
    clause_name: Mapped[str] = mapped_column(String(300))
    section_path: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    content: Mapped[str] = mapped_column(Text)


class RagIngestState(Base, UpdateAtMixin):
    """入库切换点：新版本全部写入后才把父块 ID 集合切换到 active。"""

    __tablename__ = "rag_ingest_state"

    product_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    active_parent_ids: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    pending_parent_ids: Mapped[list[str] | None] = mapped_column(ARRAY(Text), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="active")
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
