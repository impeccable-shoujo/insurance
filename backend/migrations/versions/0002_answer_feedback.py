"""add answer_feedback table

Revision ID: 0002_answer_feedback
Revises: 0001_baseline
Create Date: 2026-12-08

S-1 回答反馈与评测闭环：用户可对每条 AI 回答点赞/点踩并留一句话原因。
已有库通过 `alembic upgrade head` 应用；空数据卷由 init SQL 直接建表。
"""
from collections.abc import Sequence

from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002_answer_feedback"
down_revision: str | None = "0001_baseline"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "answer_feedback",
        postgresql.Column("id", postgresql.UUID(), primary_key=True),
        postgresql.Column("user_id", postgresql.BIGINT(), nullable=False),
        postgresql.Column("thread_id", postgresql.UUID(), nullable=False),
        postgresql.Column("message_id", postgresql.VARCHAR(64), nullable=False),
        postgresql.Column("rating", postgresql.VARCHAR(10), nullable=False),
        postgresql.Column("reason", postgresql.TEXT(), nullable=True),
        postgresql.Column("message_snippet", postgresql.TEXT(), nullable=True),
        postgresql.Column(
            "created_at",
            postgresql.TIMESTAMP(timezone=True),
            server_default=op.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        postgresql.CheckConstraint(
            "rating IN ('up', 'down')", name="chk_answer_feedback_rating"
        ),
        postgresql.ForeignKeyConstraint(["user_id"], ["users.id"]),
        postgresql.UniqueConstraint(
            "user_id", "thread_id", "message_id", name="uk_answer_feedback_user_thread_message"
        ),
    )
    op.create_index(
        "idx_answer_feedback_user_created",
        "answer_feedback",
        ["user_id", op.text("created_at DESC")],
    )


def downgrade() -> None:
    op.drop_index("idx_answer_feedback_user_created", table_name="answer_feedback")
    op.drop_table("answer_feedback")
