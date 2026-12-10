"""add products.clause_no

Revision ID: 0003_products_clause_no
Revises: 0002_answer_feedback
Create Date: 2026-12-08

S-3 引用定位增强：条款注册号/备案号入库，随引用 payload 下发给前端展示。

空数据卷由 init SQL 建列并写入已知注册号；存量库通过本迁移补列，
同时回填同一批种子值，保证"新库"与"升级后的库"数据一致。
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_products_clause_no"
down_revision: str | None = "0002_answer_feedback"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# 与 deploy/postgres/init/01-init-biz-schema.sql 中的种子一致
CLAUSE_NO_SEEDS: tuple[tuple[str, str], ...] = (
    ("人保小学童2号Pro学平险学生幼儿意外伤害条款.pdf", "C00000232312022011201611"),
    ("众安尊享e生百万医疗险2026版条款.pdf", "C00017932512025120573893"),
    ("太平洋小蜜蜂6号综合意外险条款.pdf", "C00001432312022062408591"),
)


def upgrade() -> None:
    op.add_column("products", sa.Column("clause_no", sa.String(60), nullable=True))
    op.execute(
        sa.text(
            "COMMENT ON COLUMN products.clause_no IS "
            "'条款注册号/备案号，从条款 PDF 首页提取，用于引用溯源展示'"
        )
    )
    for clause_name, clause_no in CLAUSE_NO_SEEDS:
        op.execute(
            sa.text(
                "UPDATE products SET clause_no = :clause_no, updated_at = CURRENT_TIMESTAMP "
                "WHERE clause_name = :clause_name AND clause_no IS NULL"
            ).bindparams(clause_no=clause_no, clause_name=clause_name)
        )


def downgrade() -> None:
    op.drop_column("products", "clause_no")