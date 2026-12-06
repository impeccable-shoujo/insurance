"""baseline schema

Revision ID: 0001_baseline
Revises:
Create Date: 2026-12-06

全量 schema 由 deploy/postgres/init/*.sql 在空数据卷首次启动时创建（含种子数据）。
本基线仅用于标记该初始状态，使后续增量变更可通过 `alembic upgrade head` 应用。

The full schema is provisioned by deploy/postgres/init/*.sql on fresh volumes
(including seed data). This baseline only marks that initial state so that
subsequent incremental changes can be applied via `alembic upgrade head`.
"""
from collections.abc import Sequence

revision: str = "0001_baseline"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
