from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from common.models import Base, CreateAtMixin, UpdateAtMixin
from modules.user.models import User  # noqa: F401  导入即注册 users 表，保证外键可解析


class InsurancePlan(Base, CreateAtMixin, UpdateAtMixin):
    __tablename__ = "insurance_plans"
    __table_args__ = (Index("idx_insurance_plans_user", "user_id", "status"),)

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"))
    plan_name: Mapped[str] = mapped_column(String(120))
    summary: Mapped[str | None] = mapped_column(Text)
    insured_profile: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )
    annual_premium_budget: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    status: Mapped[str] = mapped_column(
        String(30),
        default="uninsured",
        server_default="uninsured",
    )


class InsurancePlanItem(Base, CreateAtMixin, UpdateAtMixin):
    __tablename__ = "insurance_plan_items"
    __table_args__ = (
        UniqueConstraint("plan_id", "product_id", name="uk_insurance_plan_items_plan_product"),
        Index("idx_insurance_plan_items_plan", "plan_id", "status"),
    )

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )
    plan_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("insurance_plans.id", ondelete="CASCADE"),
    )
    product_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("products.id"))
    priority: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    recommendation_reason: Mapped[str | None] = mapped_column(Text)
    annual_premium_budget: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    status: Mapped[str] = mapped_column(
        String(30),
        default="uninsured",
        server_default="uninsured",
    )