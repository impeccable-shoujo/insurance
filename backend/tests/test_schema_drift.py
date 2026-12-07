"""ORM 元数据必须与 init SQL 建出的真实库完全一致。

这是 P1-5 的回归护栏：`deploy/postgres/init/*.sql` 是建表真相，ORM 是查询真相，
两者一旦漂移，`alembic revision --autogenerate` 就会生成「删外键 / 删列」的错误迁移。

设置 `TEST_DATABASE_URL` 后运行（CI 的 integration job 会先 apply init SQL）：
    TEST_DATABASE_URL=postgresql+asyncpg://postgres:postgres@127.0.0.1:5432/insurance_test
"""

import os

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool

import modules.chat_thread.models  # noqa: F401
import modules.claim.models  # noqa: F401
import modules.insurance_plan.models  # noqa: F401
import modules.product.model  # noqa: F401
import modules.user.models  # noqa: F401
import rag.models  # noqa: F401
from common.models import Base
from migrations.schema_scope import OWNED_TABLES, include_object

# 注释差异不算结构漂移：init SQL 用 COMMENT ON 写中文说明，ORM 不重复声明，
# alembic 会把它理解成「删注释」。env.py 里的 strip_comment_ops 已做同样处理。
COMMENT_OPS = {"modify_comment", "add_table_comment", "remove_table_comment"}


def structural_diffs(diffs: list) -> list:
    result = []
    for diff in diffs:
        kind = diff[0] if isinstance(diff, tuple) else diff[0][0]
        if kind not in COMMENT_OPS:
            result.append(diff)
    return result


def sync_url(url: str) -> str:
    return url.replace("+asyncpg", "+psycopg")


@pytest.mark.integration
def test_orm_metadata_matches_init_sql() -> None:
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("未设置 TEST_DATABASE_URL，跳过需要真实数据库的漂移检查")

    engine = create_engine(sync_url(url), poolclass=NullPool)
    try:
        with engine.connect() as connection:
            context = MigrationContext.configure(
                connection,
                opts={"include_object": include_object, "compare_type": True},
            )
            diffs = compare_metadata(context, Base.metadata)
    finally:
        engine.dispose()

    assert structural_diffs(diffs) == [], f"ORM 与 init SQL 不一致：{structural_diffs(diffs)}"


@pytest.mark.integration
def test_owned_tables_all_exist_in_database() -> None:
    from sqlalchemy import inspect

    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("未设置 TEST_DATABASE_URL")

    engine = create_engine(sync_url(url), poolclass=NullPool)
    try:
        existing = set(inspect(engine).get_table_names())
    finally:
        engine.dispose()

    assert OWNED_TABLES <= existing, f"缺失表：{sorted(OWNED_TABLES - existing)}"