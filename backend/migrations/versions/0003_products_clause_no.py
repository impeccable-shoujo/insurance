"""add products.clause_no

Revision ID: 0003_products_clause_no
Revises: 0002_answer_feedback
Create Date: 2026-12-08

S-3 引用定位增强：条款注册号/备案号入库，随引用 payload 下发给前端展示。
"""
from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

revision: str = "0003_products_clause_no"
down_revision: str | None = "0002_answer_feedback"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("products", sa.Column("clause_no", sa.String(60), nullable=True))
    comment = sa.text(
        "COMMENT ON COLUMN products.clause_no IS "
        "'条款注册号/备案号，从条款 PDF 首页提取，用于引用溯源展示'"
    )
    op.execute(comment)


def downgrade() -> None:
    op.drop_column("products", "clause_no")
