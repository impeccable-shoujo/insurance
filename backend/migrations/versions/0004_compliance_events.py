"""add compliance_events table

Revision ID: 0004_compliance_events
Revises: 0003_products_clause_no
Create Date: 2026-12-09

S-5 合规护栏：流式回答结束后做红线词检测，命中即发 compliance_warning
事件并留痕本表，供运营审计与词表调优。

这里的所有对象必须与 init SQL 完全一致（列类型、约束名、索引名），
否则 tests/test_schema_drift.py 的漂移检查会失败。
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004_compliance_events"
down_revision: str | None = "0003_products_clause_no"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "compliance_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("thread_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("message_id", sa.String(64), nullable=True),
        sa.Column("matched_rules", postgresql.ARRAY(sa.Text()), nullable=False),
        sa.Column("answer_snippet", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
    )
    op.create_index(
        "idx_compliance_events_created",
        "compliance_events",
        [sa.text("created_at DESC")],
    )
    op.execute(
        "COMMENT ON TABLE compliance_events IS "
        "'AI 回答合规红线命中留痕：检测到承诺性话术时记录，供运营审计与词表调优'"
    )


def downgrade() -> None:
    op.drop_index("idx_compliance_events_created", table_name="compliance_events")
    op.drop_table("compliance_events")