"""add answer_feedback table

Revision ID: 0002_answer_feedback
Revises: 0001_baseline
Create Date: 2026-12-08

S-1 回答反馈与评测闭环：用户可对每条 AI 回答点赞/点踩并留一句话原因。
已有库通过 `alembic upgrade head` 应用；空数据卷由 init SQL 直接建表。

这里的所有对象必须与 init SQL 完全一致（列类型、约束名、索引名），
否则 tests/test_schema_drift.py 的漂移检查会失败。
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002_answer_feedback"
down_revision: str | None = "0001_baseline"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "answer_feedback",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("thread_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("message_id", sa.String(64), nullable=False),
        sa.Column("rating", sa.String(10), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("message_snippet", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint("rating IN ('up', 'down')", name="chk_answer_feedback_rating"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.UniqueConstraint(
            "user_id",
            "thread_id",
            "message_id",
            name="uk_answer_feedback_user_thread_message",
        ),
    )
    op.create_index(
        "idx_answer_feedback_user_created",
        "answer_feedback",
        ["user_id", sa.text("created_at DESC")],
    )


def downgrade() -> None:
    op.drop_index("idx_answer_feedback_user_created", table_name="answer_feedback")
    op.drop_table("answer_feedback")