# PostgreSQL 初始化脚本

这些脚本由 `deploy/postgres` 容器在**数据卷为空**时按文件名顺序执行一次，用来建表并写入演示数据。之后的重启不会重复执行。

| 文件 | 内容 |
| --- | --- |
| `01-init-biz-schema.sql` | 业务表：`users` / `products` / `claims` / `policies` / `insurance_plans` / `insurance_plan_items`，以及演示种子数据（12 个产品、demo 账号、2 张保单、2 条理赔） |
| `02-init-agent-schema.sql` | Agent 侧表：`chat_threads` / `parent_chunks` / `rag_ingest_state` |
| `99-legacy-schema.sql` | 旧 Java 业务服务遗留的表（见下），当前后端零引用 |

文件名前缀决定执行顺序：`01` → `02` → `99`。`99-legacy-schema.sql` 里的表有外键指向 `users` / `products`，所以必须排在 `01` 之后。

## 遗留表（LEGACY）

`99-legacy-schema.sql` 里保留着改造前的 9 张表：`app_metadata`、`rate_table_files`、`rate_plans`、`rate_table_items`、`premium_quotes`、`orders`、`product_pricing_schemas`、`insurer_api_adapters`、`product_pricing_bindings`。

当前后端**没有任何代码引用**它们，保留的原因只是「历史迁移链完整 + 演示时能看到数据」。确认不再需要时，直接删除 `99-legacy-schema.sql` 即可，同时检查：

```bash
grep -rn "orders\|rate_plans\|premium_quotes\|product_pricing\|insurer_api" backend --include=*.py
```

拆分时做过等价性验证：用拆分前/后的脚本各建一个空库，对比 18 张表、196 个字段、71 个约束、46 个索引与全部种子行，结果完全一致。

## 与 Alembic 的关系

- 全量建表以本目录的 SQL 为准；
- `backend/migrations/versions/0001_baseline.py` 是一个空基线，只在存量库上 `stamp`，不建表；
- 后续增量变更用 `alembic revision`（只比对 `backend/migrations/schema_scope.py` 中 `OWNED_TABLES` 声明的表），记得**删掉生成迁移里的注释类操作**（alembic 会把 init SQL 的 `COMMENT ON` 理解成要删注释），然后同步更新本目录的 SQL；
- `backend/tests/test_schema_drift.py` 会在 CI 里对真实库断言「ORM 与 init SQL 结构一致」，漂移会直接失败。