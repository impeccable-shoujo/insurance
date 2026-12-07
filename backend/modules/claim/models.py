from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from common.models import Base, CreateAtMixin, UpdateAtMixin


class Policy(Base, CreateAtMixin, UpdateAtMixin):
    """保单。

    与 init SQL 的 V12 + V14 对齐：V14 为教学演示补充了投保人/被保人、
    保费保额与快照字段，漏掉这些列会让 alembic 生成「删列」迁移。
    """

    __tablename__ = "policies"
    __table_args__ = (
        Index("idx_policies_user_status_effective", "user_id", "status", text("effective_at DESC")),
        Index(
            "uk_policies_application_no",
            "application_no",
            unique=True,
            postgresql_where=text("application_no IS NOT NULL"),
        ),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"))
    product_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("products.id"))
    policy_number: Mapped[str] = mapped_column(String(60), unique=True)
    status: Mapped[str] = mapped_column(String(20))
    effective_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # V14：投保流程演示字段
    application_no: Mapped[str | None] = mapped_column(String(60), nullable=True)
    holder_name: Mapped[str | None] = mapped_column(String(80), nullable=True)
    insured_name: Mapped[str | None] = mapped_column(String(80), nullable=True)
    insured_id_no_masked: Mapped[str | None] = mapped_column(String(40), nullable=True)
    insured_phone: Mapped[str | None] = mapped_column(String(40), nullable=True)
    coverage_amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    premium_amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    payment_frequency: Mapped[str | None] = mapped_column(String(30), nullable=True)
    beneficiary: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    policy_snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    coverage_snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    issued_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Claim(Base, UpdateAtMixin):
    """理赔报案。

    与 init SQL 对齐：
    - policy_id / product_id 都有外键；
    - 表里没有 created_at（只有 submitted_at 与 updated_at）；
    - claim_number 是「部分唯一索引」（历史数据允许为空），而不是唯一约束。
    """

    __tablename__ = "claims"
    __table_args__ = (
        Index(
            "uk_claims_claim_number",
            "claim_number",
            unique=True,
            postgresql_where=text("claim_number IS NOT NULL"),
        ),
        Index("idx_claims_user", "user_id"),
        Index("idx_claims_user_policy_updated", "user_id", "policy_id", text("updated_at DESC")),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"))
    policy_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("policies.id"), nullable=True
    )
    product_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("products.id"), nullable=True
    )
    claim_number: Mapped[str | None] = mapped_column(String(60), nullable=True)
    claim_type: Mapped[str] = mapped_column(String(50))
    amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(30))
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)