# S 档功能开发文档

> 日期：2026-12-08
> 输入：`2026-12-07/功能建议汇总与性价比排序.md` 的排序结果 S 档共 6 项。
> 本文只做设计，不改源码。每项包含：目标 → 代码现状 → 范围 → 技术设计 → 测试 → 验收标准 → 风险。
> 实施时按项独立开分支、独立 commit，便于回滚。

---

## 〇、统一约定

### 0.1 数据库变更清单（凡动表必查）

本项目对 schema 有一致性约束，新增/修改表时必须**同时**完成以下 5 处，否则 CI 的
`backend/tests/test_schema_drift.py`（断言 ORM 与 SQL 建表结果一致）会失败：

1. `deploy/postgres/init/01-init-biz-schema.sql`（业务表）或 `02-init-agent-schema.sql`（RAG/会话表）加 DDL；
2. 对应 ORM 模型（如 `backend/rag/models.py`、各 module 的 `models.py`）；
3. `backend/migrations/versions/` 下新增 Alembic migration（参考 `0001_baseline.py` 风格）；
4. `backend/migrations/schema_scope.py` 的 `OWNED_TABLES` 集合加入新表名；
5. 跑 `pytest backend/tests/test_schema_drift.py` 验证。

### 0.2 测试与验证命令

| 层 | 命令 |
| --- | --- |
| 后端 | `pytest`（当前约 82 个用例，需全绿） |
| 前端 | `npm run test`（Vitest）、`npm run build`、`npm run lint` |
| 人工 | 浏览器实测桌面 1440px 与移动 375px 视口 |

### 0.3 与本批相关的既有代码事实（写设计前先对齐）

| 事实 | 位置 |
| --- | --- |
| 检索工具 `query_product_clause`，引用以 `ref-001` 编号，经 `get_stream_writer` 发 `additional_info` | `backend/agents/tools.py` L71-101 |
| SSE 服务层合并多轮引用、按 message_id 持久化到 LangGraph state、结束发 `done` 事件（data 固定为 `[DONE]`） | `backend/modules/chat/service.py` |
| 前端 `ClauseSource` 类型**已预留 `clause_no` 字段**（注册号），但后端从未下发 | `frontend/src/types.ts` L63-69 |
| 引用抽屉 `ClauseSourceDetail` 已展示 clause_name / section_path / 内容并做相似度段落高亮 | `frontend/src/chat/source.tsx` |
| `parent_chunks` 只有 `product_id / clause_name / section_path TEXT[] / content`，**无页码、无条款号** | `deploy/postgres/init/02-init-agent-schema.sql` L12-19 |
| 入库链路：MinerU 解析 → LLM 改写（`is_safe_rewrite` 数值守卫）→ Markdown 标题切父块 → 子块进 Milvus；MinerU 失败回退 pypdf 逐页拼接 | `backend/rag/pipeline.py` |
| 检索链路：Milvus 向量召回子块 → 反查父块 → `rag_ingest_state.active_parent_ids` 过滤 | `backend/rag/retriever.py` |
| 无任何 feedback/反馈表；`modules/` 现有 chat、chat_thread、claim、insurance_plan、product、user 六个模块 | `backend/modules/` |
| 前后端均**无 PDF 生成依赖**（后端仅 pypdf 用于读取） | `backend/pyproject.toml`、`frontend/package.json` |
| 产品对比已有独立方案文档，前端零后端改动 | `2026-12-07/产品对比功能方案.md` |

---

## 一、S-4 产品对比（前端结构化对比表）

> 排名 4，价值 4.0 / 成本 2.0。已有完整方案文档，本节只做**落地索引 + 补充裁决**，不重复设计。

### 1.1 设计来源

以 `2026-12-07/产品对比功能方案.md` 为准，要点：

- 数据源完全复用 `listProducts('all')`，**后端零改动**；
- `localStorage` 只存产品 ID 数组（key `hm-compare-ids`），与接口返回求交集过滤下架产品；
- 新增 `frontend/src/compare/` 下 `useCompare.ts`、`CompareBar.tsx`、`CompareTable.tsx`；
- 改动 `ProductCard.tsx`（加入/移出对比按钮）、`HomePage.tsx`（挂载）；
- 上限 3 款、移动端卡片式布局、参考保费标注"以实际投保试算为准"。

### 1.2 本批补充的两条裁决（来自汇总文档分歧 2）

1. **不做"AI 差异解读"**。那需要后端组装多产品上下文并约束模型不许编条款，成本从 2 涨到 3，不属于 S 档范围。对比表保持纯结构化字段。
2. **实施顺序放在六个 S 档里的第一个**：它不碰后端、不碰 schema，可以先独立交付并验证前端测试流程。

### 1.3 测试

- Vitest：`useCompare` 的增删/上限/持久化/交集过滤逻辑单测；
- 组件测试：CompareBar 显隐与清空、CompareTable 字段渲染；
- 人工：375px 视口不横向溢出、刷新保留、下架过滤。

---

## 二、S-2 免责条款专项检索

> 排名 2，价值 4.0 / 成本 1.5。核心思路：**不给免责条款单独建索引，而是给现有检索加"章节过滤"维度**——`parent_chunks.section_path` 早已存了 Markdown 标题层级路径（如 `["责任免除", "责任免除的情形"]`）。

### 2.1 目标

用户问"这款产品哪些情况不赔""既往症赔不赔"时，模型优先在**免责/除外责任章节**内检索，避免被保障责任章节的相似文本带偏。

### 2.2 范围

- 做：`query_product_clause` 工具新增可选 `section` 参数；检索层支持按 `section_path` 过滤；工具 docstring 更新以引导模型在免责类问题上主动传参；agent 提示词补充使用指引。
- 不做：新增独立工具（避免工具数量膨胀）；不做用户可见的前端改动（本项纯后端）。

### 2.3 技术设计

**① 工具签名**（`backend/agents/tools.py`）：

```python
async def query_product_clause(
    query: str,
    product_id: int,
    k: int = 3,
    section: str | None = None,   # 新增：章节关键词，如"责任免除"、"等待期"
) -> str:
```

**② 检索层**（`backend/rag/retriever.py` 的 `retrieve` 加 `section: str | None = None`）：

策略是"**超量召回 + 章节后过滤 + 兜底直查**"：

1. 当 `section` 非空时，向量召回量从 `k` 提到 `k * 4`（`fetch_k` 同步放大），拿到父块后在内存里过滤：`any(section 关键词 in p for p in parent.section_path)`；
2. 过滤后若结果非空，截取前 `k` 个返回；引用编号 `ref-001` 逻辑不变；
3. 过滤后为空的兜底：直接对 `parent_chunks` 做一次 `content ILIKE '%关键词%'`（限定 `product_id` 且 `active_parent_ids` 可见），按命中位置截取上下文段落——保证"问免责必答免责"，而不是答一句"没有查到相关条款"。

**③ 过滤放在父块层而不是 Milvus expr**：Milvus 存的是子块，`section_path` 在父块上；子块 metadata 只带 `parent_id`，把 section 塞进 Milvus schema 需要重建集合，成本远超收益。

**④ 提示词**（`backend/agents/insurance_advisor.py`）：在工具使用说明中加一句——"用户询问免责、除外、不保、等待期、既往症等'什么情况不赔'类问题时，`section` 参数传'责任免除'或对应章节名"。

### 2.4 测试

- `backend/tests/test_rag_retrieval.py` 增加：section 过滤命中、过滤为空走兜底 ILIKE、`section=None` 行为不变（回归）；
- `backend/tests/test_orchestrator.py`（或对应工具测试）：带 `section` 的工具调用返回内容全部来自目标章节。

### 2.5 验收标准

- 问"达尔文宝贝计划12号有哪些免责"，回答引用的 `[ref-xxx]` 章节路径均包含"责任免除"；
- 某产品条款里搜不到该章节时，兜底逻辑仍能返回正文命中段落；
- 不传 `section` 的既有问答质量不回退（跑既有测试确认）。

### 2.6 风险

- 条款 PDF 标题措辞不统一（"责任免除"/"除外责任"），`section_path` 匹配用**子串包含**而非全等，必要时词表归一化（`责任免除|除外责任` → 同一关键词组）；
- 兜底 ILIKE 命中的可能是正文而非标题，返回时把 `section_path` 一并带给模型即可，不强行截章。

---

## 三、S-3 引用定位增强（页码 / 条款号）

> 排名 3，价值 4.0 / 成本 2.0。现状是"粗定位已八成"：角标、抽屉、段落高亮都在跑；缺的是两个元数据——**页码**（完全没有）与**条款号/注册号**（前端字段已预留、后端从未下发）。

### 3.1 目标

引用抽屉里能显示"出自条款第 X–Y 页"与"注册号：xxx"，让用户可以拿纸质条款核对。

### 3.2 关键设计决策：页码在**检索时对齐**，不在入库时打标

两个候选方案对比：

| 方案 | 做法 | 为什么不选/选 |
| --- | --- | --- |
| A. 入库时打标 | 改 `pipeline.py`，在 MinerU/pypdf 输出里插页码标记，随父块存库；改 `parent_chunks` 表结构 | LLM 改写（`MARKDOWN_OPTIMIZATION_PROMPT`）会重排内容，标记易丢；且**需要全部产品重新入库**才能生效 |
| B. 检索时对齐（选用） | 检索命中父块后，用 pypdf 逐页提取条款文本，与父块 `content` 做文本对齐算出 `page_start/page_end` | 零迁移、零重新入库、对 LLM 改写免疫（对齐对象是原始 PDF 文本）；代价是每次检索多一次 PDF 逐页读取，可用进程内缓存消化 |

### 3.3 技术设计

**① 新增页码对齐器** `backend/rag/page_locator.py`：

```python
class PageLocator:
    """对齐父块内容与条款 PDF 原文，返回 1-based 页码区间。"""
    def __init__(self) -> None:
        self._cache: dict[str, list[str]] = {}   # clause_name -> 每页文本

    def pages(self, clause_name: str) -> list[str]:
        # pypdf 逐页 extract_text()，进程内缓存（条款只读，永不变）

    def locate(self, clause_name: str, content: str) -> tuple[int, int] | None:
        # 取 content 的首句与末句（复用源码里已有的中文分句正则思路），
        # 逐页做归一化子串匹配（去空白），返回 [first_page, last_page]；
        # 匹配不到返回 None，调用方就缺省不展示页码。
```

LLM 改写可能微调措辞，因此匹配用"归一化 + 去空白后的子串包含"，命中失败就返回 `None` 而不是猜一个页码——**宁可缺省不可错标**。

**② 条款号（注册号）入库**：

- `products` 表新增一列 `clause_no VARCHAR(60)`（注册号/备案号），走 0.1 节五处变更清单；
- 填充方式：一次性脚本 `backend/scripts/extract_clause_no.py`，对 `backend/data/raw/kb/` 下每份 PDF 第一页跑正则（`注册号|备案号|产品注册号[\s:：]*([A-Za-z0-9\-（）()]+)`），输出建议值供人工核对后以 SQL 更新；识别不出的留空；
- 每个产品只需填一次，运行时纯读取，不做动态提取。

**③ 引用 payload 扩展**（`backend/agents/tools.py` 的 `sources` dict）：

```python
sources[f"ref-{i:03d}"] = {
    "clause_name": chunk.clause_name,
    "section_path": chunk.section_path,
    "content": chunk.content,
    "clause_no": product_clause_no,                      # 来自 products.clause_no
    "page_start": ..., "page_end": ...,                  # PageLocator 结果，可为 None
}
```

`clause_no` 随工具调用查一次 `products` 表；页码对齐结果按 `(clause_name, 父块id)` 做 LRU 缓存。

**④ 前端**（改动极小，因为字段已预留）：

- `frontend/src/types.ts` 的 `ClauseSource` 增加 `page_start?: number | null; page_end?: number | null;`
- `source.tsx` 的 `sourceReferenceLabel`：有页码时追加 `（第 X–Y 页）`；`ClauseSourceDetail` 的 `<dl>` 增加"页码"一行；`clause_no` 展示逻辑已存在，无需动。

### 3.4 测试

- 新增 `backend/tests/test_page_locator.py`：构造小 PDF 夹具（pypdf 可写），验证命中、跨页、措辞微调后仍命中、完全不符返回 None；
- 工具层测试：sources payload 含新字段、`clause_no` 为空时不输出该键；
- 前端：`shared.test.ts` 风格新增 label 拼接测试；
- 回归：`test_rag_retrieval.py`、`test_chat_service.py` 全绿。

### 3.5 验收标准

- 任一引用抽屉显示"第 X–Y 页"，且打开原 PDF 对应页确有该段落；
- 有注册号的产品在抽屉与引用列表中显示"注册号"；
- 页码对齐失败时不显示页码，不报错、不出错页码。

### 3.6 风险

- PDF 是扫描件时 pypdf 提不出文本 → 返回 None 缺省，不影响主流程（后续可换 OCR，不在本批）；
- LLM 改写幅度过大导致首末句对不齐 → 已用"宁缺毋错"策略兜底；
- 性能：逐页文本有缓存，单次对齐是纯内存字符串匹配，量级无虞。

---

## 四、S-1 回答反馈与评测闭环

> 排名 1，价值 4.0 / 成本 1.5。当前系统**没有任何反馈表**，也没有反馈入口；这是后续所有 RAG/prompt 调整的唯一数据依据。

### 4.1 目标

用户可对每条 AI 回答点赞/点踩（可附一句话原因）；数据落库，并提供一个最小查询接口供后续评测脚本使用。

### 4.2 范围

- 做：`answer_feedback` 表 + 反馈提交接口 + 反馈统计查询接口；前端消息气泡下方点赞/点踩按钮，提交后可撤销改评。
- 不做：管理后台可视化（C 档）；自动触发 prompt 调优；差评自动归类（先用自由文本原因）。

### 4.3 技术设计

**① 表**（新增到 `02-init-agent-schema.sql`，与 chat 相关表同族）：

```sql
CREATE TABLE IF NOT EXISTS answer_feedback (
    id UUID PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(id),
    thread_id UUID NOT NULL,
    message_id VARCHAR(64),                -- LangGraph AIMessage id，可空（老消息没有）
    rating VARCHAR(10) NOT NULL,           -- 'up' / 'down'
    reason TEXT,
    message_snippet TEXT,                  -- 冗余存回答前 500 字，脱离 checkpointer 也能复盘
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_answer_feedback_rating CHECK (rating IN ('up', 'down')),
    UNIQUE (user_id, thread_id, message_id)   -- 幂等：同一回答一票，重复提交视为改评
);
```

> 设计要点：**冗余 `message_snippet`**。消息正文存在 LangGraph Checkpointer 里，直接做评测要跨库导出；存前 500 字让反馈表自成一体。`message_id` 允许空，因为历史消息与 interrupt 场景未必能解析出 id，此时靠 snippet 仍可分析。

**② message_id 的获取**——前后端各一处小改动：

- 后端 `chat/service.py`：`done` 事件从固定 `[DONE]` 改为携带 JSON `{"message_id": <已解析的 id 或 null>}`（`_resolve_message_id` 已有现成逻辑，直接复用）；
- 历史消息接口：`ChatMessage` 序列化补 `id` 字段（Checkpointer 的 AIMessage 本身带 id）；
- 前端 `api.ts`：解析 `done` 事件的 message_id 存到对应 `ChatMessage`（`types.ts` 加 `id?: string`）。

**③ 后端新模块** `backend/modules/feedback/`（router / schemas / service / repository，风格对齐现有 module）：

| 接口 | 说明 |
| --- | --- |
| `POST /api/v1/feedback` | body: `{thread_id, message_id?, rating, reason?}`；服务端自行截取 snippet（从 checkpointer 或请求上下文取不到就置空） |
| `GET /api/v1/feedback/stats?days=30` | 返回 up/down 计数、差评原因列表——给评测脚本与后续看板用，仅登录用户可查自己的；管理视角后续再放 |

**④ 前端**：

- `MessageContent.tsx` 在 AI 消息末尾（引用列表下方）加两个图标按钮（LikeOutlined/DislikeOutlined，Ant Design 自带）；
- 已评价态高亮；再次点击同向 = 撤销（删除），反向 = 改评（PUT 语义，靠 UNIQUE 约束 upsert）；
- 点踩时弹出可选的一句话原因输入（Popconfirm + Input，不强制）。

### 4.4 测试

- 新增 `backend/tests/test_feedback.py`：提交/改评/撤销幂等（UNIQUE 冲突走 upsert）、message_id 为空可用、stats 聚合正确；
- `test_chat_service.py`：done 事件 payload 断言更新；
- 前端：反馈按钮状态机（未评/已赞/已踩/撤销）单测；`api.test.ts` 补 done 解析；
- 回归：`test_api_contract.py` 若对 done 事件断言了 `[DONE]` 字面量需同步更新。

### 4.5 验收标准

- 点赞/点踩/改评/撤销全程无刷新错误，刷新页面后已评状态仍在（从历史接口恢复）；
- `answer_feedback` 中能查到 snippet 与 reason，评测脚本可直接 `SELECT` 使用；
- 未登录或无 message_id 的消息仍可提交（message_id 空）。

### 4.6 风险

- done 事件格式变更是**协议变更**，注意 `api.test.ts` 与 `test_api_contract.py` 两处契约测试同步；
- interrupt（方案确认）流程无最终 AI 消息，反馈按钮在该类消息上隐藏即可，不做特殊处理。

---

## 五、S-5 合规护栏（承诺性话术拦截 + 免责提示）

> 排名 5，价值 4.0 / 成本 2.0。三家建议中只有本项方案提过，但保险销售话术有硬红线（不得承诺收益、不得保证赔付），属于"出事时最贵、做起来最便宜"。

### 5.1 目标

① 降低模型输出承诺性话术的概率（事前）；② 输出里若仍出现红线表述，系统能**检测、提示、留痕**（事后）。坦率说明：流式输出场景下"事后改写已流出的文本"不可行，所以本项的定位是**提示 + 留痕 + 事后可审计**，不是硬拦截重写。

### 5.2 范围

- 做：红线词表 + 事前提示词硬化 + 流后检测事件 + 前端提示条 + 违规留痕表。
- 不做：中途截断/改写已流出的流（不可行）；拦截用户输入（方向不同）；保单/方案卡片等结构化输出的逐字段审查（后续按需扩展）。

### 5.3 技术设计

**① 红线词表** `backend/agents/compliance.py`（纯数据 + 纯函数，便于测试）：

```python
COMPLIANCE_RULES: list[tuple[str, tuple[str, ...]]] = [
    # (规则名, 触发词/正则)
    ("承诺收益", ("稳赚", "保本保息", "保证收益", "确定收益", "躺着赚")),
    ("保证赔付", ("百分百赔付", "一定能赔", "肯定赔付", "包赔")),
    ("绝对化用语", ("最好", "第一", "绝对安全", "零风险")),
]
DISCLAIMER_TEXT = "以上内容为AI生成的参考信息，具体保障责任与理赔条件以保险条款及保险公司审核为准。"
```

匹配用正则（允许"保证.*收益"这类跨词模式），词表集中一处，后续运营可维护。

**② 事前提示词硬化**（`backend/agents/insurance_advisor.py` 的 system prompt 追加一段）：明确禁止承诺收益、保证赔付、绝对化用语；介绍产品时必须带"以条款为准"。

**③ 流后检测**（`backend/modules/chat/service.py`）：

- `stream_chat` 里把已 yield 的 `message` 增量拼成全文（现有循环加一个 `answer_text` 累加器，零额外成本）；
- 流结束（`interrupts` 与 `additional_info` 处理完之后、`done` 之前）：跑 `detect(answer_text)`；
- 命中时：
  1. 发新事件 `ServerSentEvent(data=json.dumps({"rules": [...]}), event="compliance_warning")`；
  2. 写 `compliance_events` 表留痕；
  3. **不重写正文**，由前端渲染提示条。

**④ 留痕表** `compliance_events`（`02-init-agent-schema.sql`）：

```sql
CREATE TABLE IF NOT EXISTS compliance_events (
    id UUID PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(id),
    thread_id UUID NOT NULL,
    message_id VARCHAR(64),
    matched_rules TEXT[] NOT NULL,
    answer_snippet TEXT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

**⑤ 前端**（`chat/`）：`api.ts` 处理 `compliance_warning` 事件 → `ChatMessage` 加 `complianceRules?: string[]` → `MessageContent.tsx` 顶部渲染黄色 Alert："本回答可能包含夸大表述（承诺收益），请以条款为准"；同时无论命中与否，**每条 AI 回答末尾追加固定的 `DISCLAIMER_TEXT` 免责小字**（前端渲染时追加，不污染历史正文）。

### 5.4 测试

- 新增 `backend/tests/test_compliance.py`：词表逐条命中、正则边界（不误伤"非保证收益部分"这类否定语境可接受为已知限制，先从简）、detect 空文本安全；
- `test_chat_service.py`：mock agent 流中埋一句"保证收益"，断言 `compliance_warning` 事件与落库；
- 前端：Alert 渲染条件测试；
- schema：`test_schema_drift.py` 覆盖新表。

### 5.5 验收标准

- 诱导性提问（"这产品稳赚吗"）的回答若含红线词，页面出现提示条且 `compliance_events` 有记录；
- 所有 AI 回答末尾都有免责小字；
- 误报率人工抽检可接受（词表可即时调整，不需发版——词表在代码里，调整需发版，但改一个 tuple 风险极低）。

### 5.6 风险与边界

- **流式已出的内容收不回**：这是有意取舍，检测的价值在留痕与提示，不在拦截；若未来要硬拦截，需改为"整段生成完再下发"，牺牲流式体验，另行立项；
- 词表误伤正常条款转述（如"保证续保 20 年"是条款原文不是承诺话术）→ 词表只收**营销承诺类**词汇，"保证续保"这类条款术语不入选，上线后按 `compliance_events` 抽检调整。

---

## 六、S-6 PDF 导出（方案书 / 电子保单）

> 排名 6，价值 3.5 / 成本 2.0。把"发给家人看""留档"这两个真实动作补齐。

### 6.1 关键设计决策：纯前端 `window.print()` 方案，不引入 PDF 库

| 方案 | 依赖 | 中文支持 | 结论 |
| --- | --- | --- | --- |
| A. `jspdf + html2canvas` | 前端新增 2 个较重依赖 | 需嵌入中文字体文件（数 MB） | 弃 |
| B. 后端 WeasyPrint/ReportLab | 后端新增重依赖 + 中文字体配置 + 布局代码 | 需配置 | 弃（成本 > 3，超出 S 档） |
| C. 打印样式表 + `window.print()`（选用） | **零新依赖** | 浏览器原生 | 选 |

方案 C 的本质：做一个专用打印布局组件，`@media print` 下只显示它并隐藏应用外壳，用户在浏览器打印对话框里"另存为 PDF"。缺点是依赖用户手动操作，但演示与个人留档场景完全够用，且排版质量（分页、字体）反而是三者最好的。

### 6.2 范围

- 做：保险方案页的"导出方案书"（方案 + 方案项 + 推荐理由 + 免责声明）；保单详情的"导出电子保单"（保单号、产品、投被保人、保障期间、保费保额、状态水印）。
- 不做：真电子签章、防伪二维码；后端归档 PDF；批量导出。

### 6.3 技术设计

**① 新增** `frontend/src/print/`：

- `PlanPrintView.tsx`：读取方案数据（复用方案页现有接口数据，**不新增后端接口**）渲染 A4 版式：标题、方案名、被保人画像摘要、预算、按 `priority` 排序的产品项表（产品/公司/参考保费/推荐理由）、页脚免责声明；
- `PolicyPrintView.tsx`：保单要素表 + 状态提示（`pending`/`expired` 时加明显水印文字"尚未生效"/"已失效"，避免截图滥用）；
- `print.css`：`@media print { body * { display:none } … }` 或更稳妥的 `visibility` 方案 + `@page { size: A4; margin: 18mm }`。

**② 打印工具** `frontend/src/print/usePrint.ts`：临时挂载打印视图 → `document.title` 改为目标文件名（浏览器默认以此命名 PDF）→ `window.print()` → 还原。

**③ 入口按钮**：方案页、保单详情各加一个"导出 PDF"按钮（`FilePdfOutlined`），点击即调 `usePrint`。

**④ 数据来源核对**：保单导出依赖 `policies` V14 扩展字段（holder_name、insured_name、coverage_amount、premium_amount 等），字段**已在库里**；演示种子数据里这些字段是否已填需实施时确认，若为空则电子保单导出对种子保单显示"未填写"占位，不阻塞功能。

### 6.4 测试

- Vitest：`PlanPrintView`/`PolicyPrintView` 渲染快照与字段映射；水印条件（按 status）；
- `usePrint`：mock `window.print` 断言 title 临时替换与还原；
- 人工：Chrome/Edge 打印预览分页正确、页脚免责在每页底部（`position: fixed` 打印技巧）、375px 下打印视图仍为 A4 版式（打印与屏显分离）。

### 6.5 验收标准

- 导出的方案书/电子保单在打印预览中即为最终 PDF，排版无溢出、无应用外壳元素；
- 文件名默认为"方案名-日期"/"保单号"；
- 不生效/已失效保单带水印。

### 6.6 风险

- 打印体验因浏览器而异（Safari 分页策略不同）→ 以 Chrome/Edge 为准，文档注明；
- 未来若要"服务器生成、可下载链接"的正式 PDF，再引入后端方案，本批的前端版式组件可平移为后端模板参考。

---

## 七、实施顺序与批次划分

按"依赖关系 + 交付节奏"排序（与性价比排名略有出入，原因是 S-1/S-3 都要动 SSE 协议与历史消息序列化，合在一个批次做能少返工一次）：

| 批次 | 内容 | 改动面 | 说明 |
| --- | --- | --- | --- |
| 1 | S-4 产品对比 | 纯前端 | 已有完整方案，热身并验证测试流程 |
| 2 | S-2 免责检索 → S-3 引用定位 | 后端为主，S-3 含一处 schema 变更（products.clause_no） | 同属"检索与引用"主题；S-3 的前端改动极小 |
| 3 | S-1 反馈闭环 → S-5 合规护栏 | 后端协议（done 事件、新 SSE 事件）+ 两个新表 + 前端 | 两者共享"消息级留痕"基础设施（snippet、message_id），合并实施 |
| 4 | S-6 PDF 导出 | 纯前端 | 收尾，不碰后端 |

每批完成后：跑全量 `pytest` + `npm run test` + `npm run build`，更新 README 功能说明，独立 git commit。

## 八、一句话总结

S 档六项的共同特征是"**接上已有的东西**"：对比表接现成列表接口、免责检索接现成 `section_path`、引用定位接现成的角标抽屉（前端 `clause_no` 字段甚至已经预留好了）、反馈与护栏接现成的 SSE 通道。真正的新增只有三张小表（`answer_feedback`、`compliance_events`、`products.clause_no` 一列）和一个页码对齐器，其余都是把"看起来要做"的东西确认成"其实已经做了"。
