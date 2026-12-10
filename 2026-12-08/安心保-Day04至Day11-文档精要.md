# 安心保项目 · Day04～Day11 文档精要

> 本文按天提炼飞书课程文档的核心内容，剔除原文档中大量的操作步骤流水账、截图说明和冗长的运行输出，只保留**目标、核心概念、接口契约和易错点**。
> 原文档中的路径使用 `app.*` 包结构、模型使用 DeepSeek、端口 8002；本项目实际落地时做了适配（见文末「落地差异」）。

---

## Day04 会话管理

**目标**：实现多轮对话所需的会话管理。会话数据拆成两部分——元数据（标题、所属用户、时间）存 `chat_threads` 表，历史消息交给 LangChain Checkpointer 管理（本日不涉及）。

**鉴权约定**：暂不实现登录，前端每次请求携带 `x-user-id` 请求头模拟当前用户（默认 1）。

**4 个接口**

| 功能 | 方法 | 路径 |
|---|---|---|
| 创建会话 | POST | `/api/v1/chat-threads` |
| 查询会话列表 | GET | `/api/v1/chat-threads` |
| 重命名会话 | PATCH | `/api/v1/chat-threads/{thread_id}` |
| 删除会话 | DELETE | `/api/v1/chat-threads/{thread_id}` |

**核心要点**

① `chat_thread.id` 既是会话表主键，也是后续传给 LangGraph 的 `thread_id`。

② 模块骨架：`models.py` / `repository.py` / `schemas.py` / `service.py` / `router.py` / `exceptions.py`。

③ 创建请求只有 `title`（可选，默认「新会话」，长度 1～200），`user_id` 是从请求头隐式读取的，用 `Header(alias="x-user-id")` 获取。

④ 列表查询必须带 `user_id` 条件，按 `updated_at`、`created_at` 倒序，最近使用的排最前。

⑤ 重命名/删除前用 `find_owned(thread_id, user_id)` 联合查询——会话不存在或不属于当前用户，**统一返回「会话不存在」**，避免泄露他人会话信息。

⑥ 删除成功返回 `204 No Content`；本日只删业务表记录，Checkpointer 状态的清理留到 Day06。

**统一异常处理（本日重点）**

① 反模式：每新增一个业务异常就在 `main.py` 加一个 `@app.exception_handler`，异常多、无统一父类、状态码/错误码/提示信息无法复用。

② 正解：定义 `ApplicationError` 基类，自带 `status_code` / `code` / `message` 三个字段；业务异常继承它并覆盖字段；`main.py` 只注册**一个**全局处理器，捕获基类即可。以后新增业务异常无需改 `main.py`。

③ 统一处理的只是主动定义的业务异常；参数校验异常、程序 Bug 仍交给 FastAPI 自身处理。

**易错点**

① 异步事务中更新 `updated_at` 后要先 `flush()` 再 `refresh()`，否则序列化响应时读取过期属性会触发 `MissingGreenlet`。

② Repository 只负责 `add/delete` 对象，事务统一由 Service 的 `async with session.begin()` 管理。

---

## Day05 LangChain

**目标**：掌握 ToolCalling 原理，会用 LangChain 创建 Agent、实现会话记忆、MCP 和流式输出。

**Agent 是什么**

① LangChain 创始人的技术定义：Agent 是**用 LLM 决定应用程序控制流**的系统。

② 通俗理解：`LLM = 大脑`，`Agent = 大脑 + 工具（手脚）`，能主动拆解任务、调用工具、整合实时信息。

③ ReAct 模式：Reasoning（推理）→ Action（调用工具）→ Observation（观察结果）→ 循环，直到能回答。

**ToolCalling 原理（本日核心）**

① 工具本质就是函数；模型在云端，无法直接调用本地函数。

② 流程：本地定义函数 → 把函数名/参数格式/描述随请求发给模型 → 模型返回 `tool_calls`（函数名+参数）→ 本地执行函数 → 把结果回传模型 → 模型生成自然语言答案。

③ 手写 Agent 的套路：调用 LLM 传 `tools` 参数 → 解析返回的 `tool_calls` 并调用 → 把结果发回 LLM。LangChain 把这些全部自动化了。

**LangChain 生态**

① `LangChain`：快速构建 Agent，统一 API，兼容任何模型提供商。

② `LangGraph`：从底层控制工作流，支持 Memory、HITL（人机协同）。

③ `Deep Agents`：构建处理复杂多步骤任务的智能体。

④ `LangSmith`：测试、观察、评估、部署平台。

⑤ LangChain 1.x 之后，Agent 的底层实现已全部基于 LangGraph。

**模型与消息**

① `init_chat_model(model, ...)`：默认支持的模型（如 deepseek、gpt）只传模型名即可自动推断 provider 和 key；兼容 OpenAI 但未被默认支持的（如百炼 qwen）需传 `model_provider="openai"` + `base_url` + `api_key`；专用模型（如 Ollama）用 `ChatOllama` 类。

② 两种调用：`invoke()` 阻塞、`stream()` 流式。

③ 消息类型：`SystemMessage`（角色设定）、`HumanMessage`（用户输入）、`AIMessage`（模型响应）、`ToolMessage`（工具结果）。

④ 结构化输出：`model.with_structured_output(schema=Pydantic类)`，直接得到对象。

⑤ V3 流式 `stream_events`：返回流包含 `stream.messages`、`message.text`、`stream.values`、`stream.output`、`stream.subgraphs`、`stream.extensions`（自定义事件）。

**工具（Tools）三种定义方式**

① `@tool("名称", description="...")` 装饰器属性；② 函数文档注释（**推荐**，工具名=函数名，描述=docstring，docstring 必写否则报错）；③ `@tool(args_schema=BaseModel)` 用 Pydantic 描述复杂参数。

② 两个保留参数名不能用作自定义参数：`config`（运行时配置）、`runtime`（运行时上下文）。

**MCP**

① 定位：AI 世界的 USB 接口协议，标准化 LLM 应用获取/调用工具的方式，解决工具重复定义和对接各种公共服务的问题。

② 三角色：`MCP Server`（提供服务的）、`MCP Client`（连接 Server 读取工具信息）、`MCP Host`（协调 Client 的 AI 应用，如 Agent）。

③ 两种传输：`stdio`（本地子进程通信，无网络延迟）、`streamable_http`（基于 SSE 的 HTTP，有网络延迟）。

④ LangChain 用法：`MultiServerMCPClient` 配置服务 → `await client.get_tools()` → 工具传给 Agent，调用必须用 `ainvoke()`（MCP 工具是异步的）。

**记忆**

① 短期记忆 = 当前会话的上下文（对话历史、任务状态）；长期记忆 = 跨会话的知识、经验、偏好。**不要按字面理解为「断电就丢 / 永久保存」**。

② LangChain 把消息列表记录在 AgentState 中，每次交互生成一个 `AgentStateSnapshot`，同一 `thread_id` 的快照拼成完整历史。

③ Checkpointer 实现：`InMemorySaver` / `SqliteSaver` / `PostgresSaver`；调用时指定 `config = {"configurable": {"thread_id": "..."}}` 唤起对应记忆。

④ 长会话策略：修剪消息、删除消息、总结消息（`SummarizationMiddleware`，`trigger`/`keep` 可按 token 数或消息数配置）。

---

## Day06 保险顾问 Agent

**目标**：用 Postgres 实现 Agent 短期记忆、用 FastAPI 管理生命周期、用 SSE 实现流式对话、实现会话历史查询/删除、接入产品查询工具、生成并保存保险方案。

**PostgreSQL Checkpointer**

① 依赖：`langgraph-checkpoint-postgres` + `psycopg[binary,pool]`；Web 项目用 `AsyncPostgresSaver`。

② 连接协议差异：SQLAlchemy 用 `postgresql+asyncpg`，Checkpointer 用 `postgresql`（psycopg）——同一数据库、两种协议，从同一份配置生成两个 URL 即可。

③ 初始化：`AsyncConnectionPool(open=False)` → `await open()` → `await wait()` → `AsyncPostgresSaver(pool)` → `await setup()`（幂等建表）。`autocommit=True` + `row_factory=dict_row` 是 Checkpointer 的硬性要求。

④ Checkpointer 属于基础设施，放 `infra/checkpointer.py`，用模块级连接池保证全应用只一份，由 FastAPI `lifespan` 管理启停。

**Windows 事件循环坑（重要）**

① psycopg 异步连接不能跑在 `ProactorEventLoop` 上，必须用 `SelectorEventLoop`。

② 在 `main.py` 里用 `uvicorn.run(..., loop="asyncio:SelectorEventLoop" if sys.platform == "win32" else "auto")`。

③ 因此启动命令必须是 `python -m main`，**不能**用 `uvicorn main:app`（后者会绕过设置、显式创建 Proactor 导致卡在启动）。

**Agent 生命周期**

① Agent 只在应用启动时创建一次，存到 `app.state.agent`，所有请求复用——避免重复初始化模型和工具、避免不同请求用不同运行时对象。

② `lifespan` 顺序：检查 DB → 初始化 Checkpointer → 创建 Agent → yield → 关闭 Checkpointer → 关闭 DB。

③ 显式传 `api_key`（Pydantic Settings 只读 `.env` 生成配置对象，不会写回系统环境变量，`init_chat_model` 不一定读得到）。

**基础对话 → SSE 流式对话**

① `POST /api/v1/chat`，请求体 `thread_id`（UUID）+ `message`；`thread_id` 既是业务会话 ID 也是 Checkpointer 的会话标识。

② Service 先用 `find_owned` 校验归属，再用 `agent.ainvoke()` 验证链路，最后改造成 SSE。

③ SSE 基于 HTTP `text/event-stream`，字段有 `event` / `data` / `id` / `retry`，消息间以两个 `\n` 分隔；FastAPI 用 `EventSourceResponse` + `ServerSentEvent`，响应头自动设置。

④ 流式改造：`astream_events(version="v3")` → 遍历 `stream.messages` → `message.text` 逐片段 `yield ServerSentEvent(data=text, event="message")`，最后发 `done` 事件。

**会话历史**

① `agent.aget_state(config)` 返回 `StateSnapshot`，历史消息在 `snapshot.values["messages"]`；`checkpointer.adelete_thread(thread_id)` 删除该会话全部 checkpoint。

② `GET /chat-threads/{id}/messages`：只返回 `HumanMessage`（user）和 `AIMessage`（assistant），过滤掉工具调用消息；`role` 为 `user`/`assistant`。

③ 删除会话时同步调用 `adelete_thread()` 清理 Checkpointer 状态（修复 Day04 遗留）。

**保险查询工具**

① `query_candidate_products(categories, premium_min, limit_per_category)`：调用 `ProductService.list_candidates()`，结果用 `jsonable_encoder` 转成 JSON 返回给模型。

② 工具单独放 `agents/tools.py`，Agent 初始化文件只负责组装。

**保险方案保存（了解）**

① 两张表：`insurance_plans`（一份完整方案）+ `insurance_plan_items`（方案中的一款产品），通过 `plan_id` 关联；保存时先写方案拿到 ID 再写方案项，整体一个事务。

② 总预算由 Service 根据所有方案项的预算求和，不让模型重复填写，避免不一致。

③ Context 传递 `user_id`：定义 frozen dataclass `InsuranceAgentContext`，工具通过 `runtime: ToolRuntime[InsuranceAgentContext]` 取 `runtime.context.user_id`——**user_id 由后端控制，不作为工具参数暴露给模型**，防止模型伪造用户 ID。

④ 遗留问题：模型生成方案后立即写库，用户没有确认机会——Day11 用 `interrupt` 解决。

---

## Day07 RAG

**目标**：理解 RAG 原理，掌握 LangChain 的 RAG 组件（文档加载、切分、向量化、向量库、检索）。

**RAG 是什么**

① 解决 LLM 的知识局限和时间局限（幻觉）。Retrieval-Augmented Generation = 通过检索额外知识作为上下文来增强生成。

② 核心思路：外挂知识库 → 知识切分 → 只携带与问题相关的片段（解决上下文超限和 Token 成本）。

③ 向量相似度：把问题和知识片段都转成向量，比较距离判断语义接近程度。常见度量：余弦相似度、欧氏距离、点积。

④ 向量库：企业首选 Milvus（开源免费、性能强）；个人测试用 Milvus Lite（不支持 Windows）或 Chroma。

**两阶段流程**

① 离线（构建知识库）：知识加载 → 切分 → 向量化 → 存向量库。

② 在线（检索回答）：问题向量化 → 召回 TopN → 拼接提示词 → 生成回答。

③ LangChain 对应组件：`Document Loader` / `Text Splitter` / `Embeddings` / `VectorStore`。

**文档加载（Document Loaders）**

① `BaseLoader.load()` 返回 `list[Document]`，Document 含 `page_content` + `metadata`。

② `PyPDFLoader` 两种模式：`single`（整个文档一个 Document）、`page`（每页一个）；对复杂 PDF 效果差，格式混乱。

③ `MinerU`（推荐）：上海 AI 实验室出品，擅长中文、复杂表格、公式、多栏、扫描件。公共 API 每天免费 5000 个 ≤200 页文档，<20 页不限量。

④ MinerU 两种模式：`flash_extract()`（Flash 模式免 token，≤20页）、`extract()`（Precision 模式需 token，≤200页）；扫描件加 `ocr=True`。

**文本切分（本日重点）**

① 矛盾：块越大语义越完整但检索精度越低；块越小精度越高但语义可能不完整。

② 五种策略：固定长度（不推荐，易截断）、**递归切分（通用首选）**、语义切分（成本高）、结构感知切分（Markdown/HTML 标题）、滑动窗口（高重叠保留上下文）。

③ `RecursiveCharacterTextSplitter`：`chunk_size`（默认 4000）、`chunk_overlap`（默认 200）、`separators`（优先级列表 `["\n\n", "\n", "。", ""]`）——按优先级逐级降级切割，最后按字符硬截断。

④ `MarkdownHeaderTextSplitter`：按标题层级切，能记住章节路径；**未实现 TextSplitter 接口**，只有 `split_text()`，返回 `list[Document]`。

⑤ 建议组合：先用 Markdown 结构切分保证语义完整，对超大块再用递归切分，但要把 header 保留在每个子块中。

**向量化与向量库**

① `OllamaEmbeddings(model="qwen3-embedding:0.6b", dimensions=1024)`；也可用 `DashScopeEmbeddings(model="text-embedding-v4")`。

② `embed_query()` 向量化单个问题，`embed_documents()` 批量向量化文档。

③ `VectorStore` 把向量库和 Embedding 合并：`add_documents()` 存储时自动向量化，`similarity_search()` 检索时自动把问题向量化。

④ `similarity_search(query, k, filter, score_threshold)`；带得分用 `similarity_search_with_score()`，返回 `list[tuple[Document, float]]`。

⑤ 参数建议：`chunk_size` 200～1000，`chunk_overlap` 取 10%～20%，`k` 取 3～10。

**RAG 三种架构**

① `2-Step RAG`：每次都检索再生成，流程可控但问候语也会触发检索（浪费），适合 FAQ、文档问答。

② `Agentic RAG`：把检索封装为 Tool，由 LLM 自主判断何时检索、检索什么，可多次检索；适合研究助手、复杂问答——**本项目采用**。

③ `Hybrid`：结合两者并加入答案验证环节，适合对质量要求极高的领域。

---

## Day08 Milvus

**目标**：掌握 Milvus 的 Schema/Index 定义、稠密/稀疏向量、混合检索与重排。

**基本概念**（对标 MySQL）

① `Collection` = Table，`Field` = Column，`Entity` = Row。

② Schema 属性：主键 `is_primary`/`auto_id`，字符串 `max_length`，向量 `dim`，数组 `element_type`/`max_capacity`。

③ 三种部署模式：Lite（Python 库，本地原型）、Standalone（单服务器 Docker，本项目用）、Distributed（K8s 集群）。

**索引三类（本日核心）**

① 稠密向量：`AUTOINDEX`/`HNSW`/`IVF_FLAT`，基于语义检索——维度固定、大部分位置有值，问题换了说法也能命中。

② 稀疏向量：`SPARSE_INVERTED_INDEX` + BM25，基于**关键词精确匹配**——词典几万到几十万维，绝大多数位置为 0，只记录非零位置和权重。适合专业名词、疾病名、条款编号（如区分「甲状腺乳头状癌」和「甲状腺髓样癌」）。

③ 标量字段：`INVERTED`/`BITMAP`，用于条件过滤缩小检索范围。

④ 稠密+稀疏不是替代而是互补，实际中混合使用（混合检索）。

⑤ 稀疏权重获取：统计式（BM25/TF-IDF，快、省资源）、学习式（BGE-M3/SPLADE，需 GPU、带语义理解）。

**Collection 操作**

① 三步：定义 Schema → 配置 Index → `create_collection()`。

② BM25 内置函数：`Function(name, input_field_names=["content"], output_field_names=["sparse"], function_type=FunctionType.BM25)`——存储和检索时 Milvus 自动生成稀疏向量。

③ 关键坑：`content` 字段必须设 `enable_analyzer=True` 和 `analyzer_params={"type": "chinese"}`（中文分词），否则 BM25 无法工作。

④ Entity 操作：`insert` / `upsert`（按 id 先删后增）/ `delete`（按 id 或 filter）。

**检索**

① `client.search()` 采用 ANN（近似近邻）算法：用索引文件快速缩小候选集再比对，比全量 kNN 快。参数：`data`（查询向量）、`anns_field`、`limit`、`search_params={"metric_type": ...}`（**必须与建索引时一致**）、`filter`、`output_fields`。

② 稠密检索擅长语义相似，专有名词可能不准；稀疏检索相反。

③ 混合检索流程：多路召回（稠密+稀疏）→ 融合重排。`client.hybrid_search(reqs, ranker, limit, output_fields)`。

④ 三种融合策略：
   - 加权求和 `WeightedRanker(w1, w2)`：需先归一化（BM25 分数 0～10+，余弦 0～1，尺度不同直接加权无意义）。
   - RRF `RRFRanker(k=60)`：只按排名融合，公式 `1/(k+rank)`，无需归一化、计算简单，但无法利用得分信息。
   - Cross-Encoder `FunctionType.RERANK`：把 query+document 一起送模型精排，精度最高但需外部 Rerank 服务。

⑤ Bi-Encoder（稠密/稀疏，可离线向量化，快，初筛）vs Cross-Encoder（实时联合计算，慢而准，精排）。

⑥ Cross-Encoder 实战：在 `deploy/milvus/user.yaml` 配 DashScope key → 定义 `create_cross_encoder_ranker()`（`provider="ali"`, `model_name="gte-rerank-v2"`）→ 传给 `hybrid_search`。

**LangChain-Milvus**

① `Milvus(embeddings, collection_name, builtin_function=BM25BuiltInFunction(analyzer_params={"type":"chinese"}), vector_field=["dense","sparse"], drop_old=True)`——自动生成 Schema/Index/Collection。

② 自定义文档 ID **必须是字符串**。

③ `similarity_search_with_score(query, k, ranker_type="weighted"/"rrf", ranker_params, expr)`；设了稀疏向量就必须传混合检索参数，否则报错。Cross-Encoder 用 `reranker=` 参数（不能用 `ranker_type`）。

---

## Day09 保险顾问 RAG

**目标**：构建真实保险条款知识库，实现基于 RAG 的条款问答和引用溯源（本项目落地最复杂的一天）。

**核心设计：父子块（本日重点）**

① 问题：保险条款有的小节很长，整节作块噪音大、检索精度低；切成小块又可能语义不完整。

② 方案：**父块**（完整条款章节）存 Postgres 保证语义完整；**子块**（小块）存 Milvus 保证检索精度，通过 `parent_id` 关联。检索时查子块 → 拿 `parent_id` → 回 Postgres 查父块 → 把父块交给 LLM。

③ 关键：必须给子块加 `product_id` 字段，检索时用 `expr=f"product_id == {id}"` 过滤——否则问 A 产品会检索出 B 产品的相似条款（重疾险都有等待期、免责条款）。

④ 数据结构：
   - 子块（Document）：`id`、`page_content`、`metadata={parent_id, product_id}`，稠密/稀疏向量由 LangChain 自动生成。
   - 父块表 `parent_chunks`：`id`(UUID)、`product_id`、`clause_name`、`section_path`(TEXT[])、`content`。

**构建知识库 Pipeline**

① 流程：解析 PDF（MinerU）→ LLM 优化 Markdown → 父子块切分 → 子块入 Milvus → 父块入 Postgres。

② LLM 优化的原因：条款是超大表格、标题藏在表格第二列，MinerU 解析后丢失标题结构。用大模型**只修正 Markdown 标题层级/编号/段落结构，严禁改写条款内容**（提示词里明确要求）。

③ 切分：`MarkdownHeaderTextSplitter`（h1～h4，切父块）→ `RecursiveCharacterTextSplitter`（chunk_size=500, overlap=50，切子块）；每个父块至少 1 个子块（块太小就把父块冗余一份当子块）；把 `section_path` 拼到子块正文开头补充语义。

④ 子块入 Milvus：`Milvus(collection_name="insurance_collection", auto_id=True, ...)`，先 `delete(expr=f"product_id=={id}")` 再 `add_documents()`。

⑤ 父块入 Postgres：`ParentChunkRepository.delete_by_product_id()` + `add_all()`，同一事务先删后加（保证覆盖式更新、不留重复）。

⑥ 一次性脚本 `scripts/ingest_rag.py`：初始化 Embedding/VectorStore/Pipeline → 查询所有 products → 逐个 `pipeline.ingest()` → 关闭资源。本项目 12 个产品。

**检索（Agentic 模式）**

① `ParentChunkRetriever.retrieve(query, k, product_id)`：`asimilarity_search(query, k, fetch_k=10, expr=product_id过滤, reranker=create_reranker(query))` → 提取 `parent_id` 用 `dict.fromkeys` 按召回顺序去重 → `repository.list_by_ids()` 批量查父块 → 按 `parent_ids` 顺序重排（数据库查询不保证顺序）。

② Reranker 用 DashScope `gte-rerank-v2`（`FunctionType.RERANK`）。

③ 生命周期：`rag/__init__.py` 模块级创建 Embedding/VectorStore/Pipeline/Retriever（Python 模块只加载一次，天然单例），`close_rag()` 在 FastAPI lifespan 结束时释放。

④ RAG Tool `query_product_clause(query, k, product_id)` 注册到 Agent；系统提示词强制要求：条款问题必须先检索、必须基于检索结果回答、不能编造。

**引用溯源（本日重点）**

① 给召回的每个父块编号：`ref-001`、`ref-002`…（`f"ref-{i:03d}"`），值为 `{clause_name, section_path, content}`。

② 提示词约束：回答中每个事实陈述必须紧跟 `[ref-001]` 标记。

③ 引用片段通过**自定义 stream 事件**传给前端（因为它不适合放进历史消息、会影响记忆）：Tool 里 `writer = get_stream_writer()` → `writer({"type": "additional_info", "data": sources})`

④ 捕获：`astream_events(..., transformers=[CustomTransformer])` → `stream.extensions["custom"]`；用 `aiostream` 的 `astream.merge()` 把 message 流和 custom 流合并，在一个事件循环里处理（不能写两个独立的 `async for`）。

⑤ SSE 输出三类事件：`message`（正文）、`additional_info`（引用映射）、`done`。

⑥ 遗留问题：custom 事件不进 Agent State，刷新页面后历史消息里引用信息丢失——Day11 解决。

---

## Day10 LangGraph（纯概念，无需改项目）

**为什么需要 LangGraph**

① AI 应用发展：简单 LLM（不能调工具/访问外部数据）→ Chain（人工固定流程，稳定但不可控）→ Agent（LLM 决定流程，智能但不稳定）。

② 自主控制程度与稳定程度是对立的两端；LangGraph 的作用是**在保持自主度的同时提高稳定性**。

③ 做法：允许自定义工作流中每个 Node——需要稳定性的用传统编程控制，需要自主的交给 LLM；工作流不再是直线 Chain，而是有分支、有循环的 Graph。

④ 三要素：`Node`（工作代码）、`Edge`（连接、控制走向）、`State`（流转数据）。

⑤ Checkpointer 带来三大能力：故障恢复、人机交互（HITL）、持久记忆。

⑥ LangChain vs LangGraph：前者是便捷开发的统一 API（简化开发、灵活度低），后者是工作流编排框架（自由度高、较繁琐）；LangChain 1.x 底层已基于 LangGraph。

**三个核心概念**

① `Node`：通常是 Python 函数，输入 State，返回要更新的字段（部分更新 dict）。`START`/`END` 是内置节点，无需定义。

② `State`：图的共享数据。默认 Reducer 是**覆盖**；用 `Annotated[type, reducer]` 自定义（如 `Annotated[list, add]` 拼接）。**并行节点同时改同一字段必须自定义 Reducer，否则冲突报错**。

③ `Edge`：
   - 普通边 `add_edge(a, b)`：固定流向，可串行可并行。
   - 条件边 `add_conditional_edges(node, router, mapping)`：router 返回值决定下一节点。
   - `Command(update={...}, goto="node_b")`：在 Node 内直接指定状态更新和跳转，无需单独写条件边。

**用 LangGraph 构建 Agent**

① State 用 `messages: Annotated[list[BaseMessage], add_messages]`，`add_messages` 负责累积消息；LangGraph 提供默认 `MessagesState`。

② 会话记忆：`compile(checkpointer=InMemorySaver())` + `config={"configurable": {"thread_id": "..."}}`。

③ Streaming：`graph.stream_events(..., version="v3")` → `stream.messages` → `message.text`。

④ 工具调用工作流：模型 `bind_tools()` → `llm_node` 调用 → `should_continue` 条件边判断有无 `tool_calls` → `tool_node` 执行 → 回到 `llm_node` 成环；可用预置的 `ToolNode` / `tools_condition` 简化。

⑤ Runtime Context：定义 dataclass → `StateGraph(..., context_schema=ContextSchema)` → Node 接收 `runtime: Runtime[ContextSchema]` → 调用时传 `context`；用于传递配置、用户敏感信息。

**Workflow 编排模式**

① 路由（Routing）：意图识别节点 → 条件边分派到不同任务节点（如天气/闲聊/翻译），是 Agent 智能决策的核心机制。

② 子图嵌套（Subgraphs）：编译好的子图可直接作为父图的一个 Node。
   - 直接嵌入 `add_node("name", compiled_subgraph)`：checkpoint 与父图集成，interrupt 自动冒泡；父子 State 共享的 key 自动投影（父→子传入，子→父按父 Reducer 写回）。
   - 包装调用：在普通节点内 `subgraph.invoke()`，State 不同时手动映射数据。

---

## Day11 优化保险顾问 Agent

**目标**：用 LangGraph 重构 Agent，按业务边界拆分工作流，由 Orchestrator 统一编排。

**Thinking In LangGraph**

① 保险客服职责：闲聊、产品咨询、组合推荐、投保、理赔、人工——每种流程不同，理论上都该由独立智能体完成。

② 简化为五类职责：闲聊、保险方案咨询推荐、理赔咨询、人工、fallback。

③ 主 Graph 六个节点：`route`（意图识别路由）、`recommendation_plan`、`claim`、`chitchat`、`human_handoff`、`fallback`。业务节点可以是普通函数、LangChain Agent 或 LangGraph 子图。

④ 主 Graph State：`messages`（跨工作流共享）、`previous_workflow`（上一轮工作流）、`active_workflow`（本轮工作流）——记录上一轮是为了支持「上一轮不是闲聊就重置闲聊计数」这类判断。

**意图识别**

① 简单寒暄（greeting/thanks/goodbye）用**规则优先**匹配，直接返回固定回复，跳到 END——省一次模型调用。

② 非寒暄消息交给模型做结构化识别，返回 `RouteResult`（意图 + 回复）。

③ 异常兜底走 `fallback` 节点。

④ 路由节点把结果写入 `previous_workflow` / `active_workflow` 并跳转到对应工作流。

**闲聊子图**

① 独立子 Graph，有自己的私有 State（闲聊轮次计数），与主 Graph 共享 `messages` 和工作流字段。

② 上一轮不是 chitchat 就重新计数；超过轮次上限返回固定引导回复（把话题引向保险）。

③ 使用父 Graph 提供的 Checkpointer 保存子图私有状态；直接嵌入主 Graph。

**stream 处理子图消息**

① 问题：引入子 Agent 后，模型消息和 Tool 的 custom 事件位于子 Graph 命名空间，根层的 `stream.messages` / `stream.subgraphs` 读不到。

② 方案一（了解）：用 `aiostream` 分别合并 `messages` 流和 `subgraphs` 流。

③ 方案二（**推荐**）：自己遍历 v3 event（`method=messages` / `method=custom`），按 `namespace` 判断来自主图还是子图，统一处理——主图和子图事件走同一套逻辑。

**接入保险推荐 Agent + 完善（了解）**

① 把 insurance_advisor 作为子 Agent 接入 `recommendation_plan` 节点（`checkpointer=True` 复用父图 Checkpointer）。

② 保存引用信息：State 增加 `additional_info: Annotated[dict[str, AdditionalInfo], merge_additional_info]`——外层 key 是 **AI 消息 id**，value 是该消息用的引用信息，按 id 合并。流式处理时记录 `final_message_id` 和引用信息，流结束后 `aupdate_state()` 写入 State；`get_history` 从 snapshot 恢复每条消息的引用。

③ 人工确认方案：`save_insurance_plan` 工具用 `interrupt()` 暂停，把方案展示给用户；`ChatRequest` 增加 `decision` 字段；用户确认后 `Command(resume=decision)` 恢复执行，`approve` 才真正保存；`get_history` 返回未完成的 interrupt。

---

## 落地差异（本项目实际实现）

① **端口**：文档用 8002，本项目统一为 **8001**（前端 `/api` 代理、Docker `backend:8001` 均一致）。

② **模型**：文档用 DeepSeek，本项目全部替换为**阿里百炼 OpenAI 兼容端点**（`core/bailian.py` 适配器，模型 `deepseek-v4.1-flash-1017`），术语里的 DeepSeek 引用已清除。

③ **包路径**：文档用 `app.*`（`app.modules` / `app.agents` 等），本项目是顶层 `modules/` / `agents/` / `core/` / `infra/` / `rag/`。

④ **MinerU**：文档默认开启，本项目因当前环境 CDN 下载被代理拦截，新增 `mineru_enabled` 开关（`.env` 设 `false`），走 pypdf + 百炼 LLM 修正 Markdown 的回退方案；网络允许时改回 `true` 重灌即可覆盖。

⑤ **文档里的两个 bug**（落地时已修正）：Day11 的 `merge_additional_info` 写成 `return left.update(right)`（返回 None），应为返回合并后的字典；批量灌入时百炼偶发返回空 content，已在 pipeline 加空内容重试。

⑥ **服务启动**：Windows 下必须 `cd backend && uv run python -m main`（走项目入口设置 SelectorEventLoop），不能用 `uvicorn main:app`。
