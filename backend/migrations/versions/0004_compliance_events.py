"""add compliance_events table

Revision ID: 0004_compliance_events
Revises: 0003_products_clause_no
Create Date: 2026-12-09

S-5 合规护栏：流式回答结束后做红线词检测，命中即发 compliance_warning
事件并留痕本表，供运营审计与词表调优。
"""
from collections.abc import Sequence

from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004_compliance_events"
down_revision: str | None = "0003_products_clause_no"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "compliance_events",
        postgresql.Column("id", postgresql.UUID(), primary_key=True),
        postgresql.Column("user_id", postgresql.BIGINT(), nullable=False),
        postgresql.Column("thread_id", postgresql.UUID(), nullable=False),
        postgresql.Column("message_id", postgresql.VARCHAR(64), nullable=True),
        postgresql.Column("matched_rules", postgresql.ARRAY(postgresql.TEXT()), nullable=False),
        postgresql.Column("answer_snippet", postgresql.TEXT(), nullable=False),
        postgresql.Column(
            "created_at",
            postgresql.TIMESTAMP(timezone=True),
            server_default=op.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        postgresql.ForeignKeyConstraint(["user_id"], ["users.id"]),
    )
    op.create_index(
        "idx_compliance_events_created",
        "compliance_events",
        [op.text("created_at DESC")],
    )
    op.execute(
        "COMMENT ON TABLE compliance_events IS "
        "'AI 回答合规红线命中留痕：检测到承诺性话术时记录，供运营审计与词表调优'"
    )


def downgrade() -> None:
    op.drop_index("idx_compliance_events_created", table_name="compliance_events")
    op.drop_table("compliance_events")
