"""Alembic 的比对范围。

`deploy/postgres/init/*.sql` 是建表真相（含种子数据）。其中 `99-legacy-schema.sql`
保留了旧 Java 服务的 9 张遗留表（orders / rate_* / premium_quotes /
product_pricing_* / app_metadata），它们没有 ORM 映射。如果不做过滤，
`alembic revision --autogenerate` 会为这些表生成删除迁移。

关于注释（已知限制）
--------------------
init SQL 用 `COMMENT ON` 给表和列写了中文说明，ORM 里不重复声明注释。alembic 会把
这种差异理解成「删除注释」，因此在 `--autogenerate` 生成的迁移里会出现一批
`alter_column(..., comment=None, existing_comment=...)` / `drop_table_comment`。
这些操作**必须手工删除**——保留会把库里的注释清空。

结构正确性由 `tests/test_schema_drift.py` 守护（设置 TEST_DATABASE_URL 后在 CI 的
integration job 运行），它把注释差异排除，只断言列/外键/索引/类型一致。
"""

from typing import Any

# 与本服务 ORM 一一对应的表；新增表时同步维护这里。
OWNED_TABLES: frozenset[str] = frozenset(
    {
        "users",
        "products",
        "claims",
        "policies",
        "insurance_plans",
        "insurance_plan_items",
        "chat_threads",
        "answer_feedback",
        "compliance_events",
        "parent_chunks",
        "rag_ingest_state",
    }
)


def include_object(
    object_: Any,
    name: str | None,
    type_: str,
    reflected: bool,
    compare_to: Any,
) -> bool:
    if type_ == "table":
        return name in OWNED_TABLES
    return True