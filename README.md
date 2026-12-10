# 安心保 · 保险智能商城

React + FastAPI 的保险商城与 AI 顾问实战项目。用户可以浏览保险产品、向智能顾问咨询条款、生成并保存保险方案；顾问基于 RAG 检索真实条款并给出 `[ref-xxx]` 引用溯源，保存方案前通过 LangGraph `interrupt` 让用户确认。

## 技术栈

| 层次 | 技术 |
| --- | --- |
| 前端 | React 18、Vite、Ant Design、TypeScript |
| 后端 | Python 3.14、FastAPI、SQLAlchemy 2（asyncpg）、Pydantic Settings |
| AI Agent | LangChain / LangGraph、阿里百炼 DashScope（OpenAI 兼容） |
| RAG | Milvus（混合检索 + gte-rerank）、Ollama Embeddings、MinerU / pypdf 解析 |
| 数据与部署 | PostgreSQL 16、etcd、MinIO、Docker Compose、Nginx |
| 工程质量 | ruff（后端 lint）、ESLint 9 flat config + Vitest（前端）、GitHub Actions（lint + 双端测试 + 构建 + schema 漂移检查） |

## 目录结构

```text
hm-insurance/
├── backend/
│   ├── agents/          # 意图路由、顾问子图、工具与 interrupt 确认、合规红线检测
│   ├── core/            # 配置、安全（JWT/CSRF/限流）、LLM、异常、日志、错误处理
│   ├── infra/           # 数据库连接、LangGraph checkpointer
│   ├── modules/         # user / chat / chat_thread / product / insurance_plan / claim / feedback
│   ├── migrations/      # Alembic 增量迁移 + autogenerate 的表范围白名单
│   ├── rag/             # 条款入库 pipeline、父子块检索、页码对齐
│   ├── scripts/         # RAG 入库、注册号提取与演示账号修复脚本
│   ├── data/raw/kb/     # 保险条款 PDF
│   └── tests/           # pytest：单元 + HTTP 契约 + schema 漂移
├── deploy/              # docker-compose 与 Postgres 初始化 SQL
├── docs/labs/           # day05~day09 教学实验（Notebook，不进运行镜像）
├── .github/workflows/   # CI：backend(ruff+pytest) / frontend(lint+test+build) / schema 漂移
├── frontend/            # React 前端
│   ├── src/chat/        # 顾问页组件：会话列表、消息、产品/保单卡片、方案确认、条款抽屉、反馈按钮
│   ├── src/compare/     # 产品对比：选择状态（localStorage）与并排对比表
│   ├── src/print/       # 方案书 / 电子保单的打印视图（浏览器打印为 PDF）
│   └── src/styles/      # 分域样式：base / chat / application / claim / responsive
└── 2026-12-05/ …        # 代码评审、改造说明与功能开发文档
```

## 前置条件

① Docker 与 Docker Compose（用于 PostgreSQL、Milvus、etcd、MinIO）

② Python 3.14 与 [uv](https://docs.astral.sh/uv/)（项目用 `uv.lock` 锁定依赖）

③ Node.js 20+ 与 npm

④ Ollama，并预先拉取 Embedding 模型：

```bash
ollama pull qwen3-embedding:0.6b
```

⑤ 阿里百炼 DashScope API Key，以及 MinerU Token（条款 PDF 解析；无 Token 时自动回退 pypdf，效果会下降）

## 快速启动

### 第一步：启动基础设施

① 首次启动前，复制配置模板并填写强密码：

```bash
cd deploy
cp .env.example .env
# 编辑 .env，替换 POSTGRES_PASSWORD、MINIO_ROOT_USER、MINIO_ROOT_PASSWORD
```

② 生成 Milvus rerank 配置（从 `backend/.env` 的 `DASHSCOPE_API_KEY` 渲染，避免密钥入库）：

```bash
python render_milvus_config.py
```

③ 启动：

```bash
docker compose -f docker-compose.yml -f docker-compose.local.yml up -d
```

`docker-compose.local.yml` 是 Bitnami MinIO 镜像的 root 权限兼容层；若使用官方 `minio/minio` 镜像，可只用主 compose 文件。

首次启动时，`deploy/postgres/init/*.sql` 会自动建表并插入产品演示数据（12 个保险产品）。该脚本**只在数据卷为空时执行**，已有数据卷不会重复初始化。

端口默认只绑定 `127.0.0.1`（PostgreSQL `5432`、Milvus `19530/9091`、MinIO `9000/9001`），不对局域网/公网暴露。Attu 管理界面默认不启动，按需启用：`docker compose --profile admin up -d attu`（端口 `3000`）。若需从其他机器访问，把 `deploy/.env` 的 `EXPOSE_HOST` 改为 `0.0.0.0`，并务必配合 HTTPS/防火墙。

### 第二步：配置环境变量

```bash
cd backend
cp .env.example .env
```

编辑 `.env`，至少填写：

```dotenv
DASHSCOPE_API_KEY=你的百炼APIKey
MINERU_TOKEN=你的MinerU Token
JWT_SECRET=至少32字节的随机字符串
```

生产环境还需设置 `COOKIE_SECURE=true`（要求 HTTPS）和 `TRUST_PROXY_HEADERS=true`（位于反向代理之后时）。若不接受 LLM 参与条款文本处理，可设置 `RAG_MARKDOWN_REWRITE=false`，入库时直接使用 PDF 解析原文。

前端代理地址默认 `127.0.0.1:8001`，如需修改：

```bash
cd frontend
cp .env.example .env.local
```

### 第三步：启动后端

```bash
cd backend
uv sync
uv run python main.py
```

服务监听 `http://127.0.0.1:8001`，健康检查 `GET /health`。Windows 上入口已设置 `SelectorEventLoopPolicy`，请用 `python main.py` 而不是直接 `uvicorn main:app`。

如果数据库是本次改造前初始化的，先执行一次演示账号密码修复（幂等）：

```bash
uv run python scripts/fix_demo_password.py
```

演示账号：`demo` / `123456`。

### 第四步：启动前端

```bash
cd frontend
npm install
npm run dev
```

浏览器打开 `http://localhost:5173`，`/api` 请求会自动代理到后端。验证打包产物时使用 `npm run preview`，同样监听 5173 并代理 `/api`（该地址已在后端 CSRF 白名单中）。

### 第五步：构建 RAG 知识库（条款问答必需）

条款问答依赖向量库中的父子块。数据库产品记录就绪、Ollama Embedding 服务可用后执行：

```bash
cd backend
uv run python scripts/ingest_rag.py
```

脚本会遍历所有产品，解析 `data/raw/kb/` 下对应 PDF，用 LLM 修正 Markdown 后切块，写入 Milvus（子块）和 PostgreSQL（父块）。LLM 输出只有通过与原文的金额/比例/期限事实校验才会采用，否则回退原始解析文本；`RAG_MARKDOWN_REWRITE=false` 可完全关闭改写。向量库连接参数统一从 `MILVUS_HOST` / `MILVUS_PORT` 读取（脚本与服务共用 `rag.get_vector_store()` 单例），不再各自硬编码。

入库以 PostgreSQL 的 `rag_ingest_state` 表为切换点：新父块与新子块全部写入后才把 `active_parent_ids` 切到新版本，检索只返回当前 active 的父块；中途失败会回滚新父块并标记 `failed`，旧版本继续可用，最后清理旧版本数据。

入库流程里的 MinerU 解析与 LLM 改写是同步阻塞调用，已通过 `asyncio.to_thread` 移出事件循环。

### 一条命令起全栈（Docker）

`deploy/docker-compose.yml` 已把基础设施、后端和前端编排在一起。前后端均从源码多阶段构建：后端用 `backend/Dockerfile`（Python 3.14 + uv、非 root、内置 healthcheck），前端用 `frontend/Dockerfile`（Node 20 构建静态资源 + Nginx 同源代理 `/api`）。

```bash
cd deploy
cp .env.example .env      # 填写 POSTGRES_PASSWORD / MINIO_ROOT_* 等
python render_milvus_config.py
docker compose --profile app -f docker-compose.yml -f docker-compose.local.yml up -d --build
```

`backend` 和 `frontend` 归在 `app` profile 下：不加 `--profile app` 时该命令只启动数据库、缓存和向量库，不会占用本地开发要用的 8001/5173 端口。镜像标签默认是 `hm-insurance-backend:latest` 和 `hm-insurance-frontend:latest`，可用 `deploy/.env` 的 `BACKEND_IMAGE` / `FRONTEND_IMAGE` 覆盖。只构建镜像（不启动）：

```bash
docker compose --profile app -f docker-compose.yml build backend frontend
```

启动后访问 `http://127.0.0.1:5173`（宿主机端口由 `FRONTEND_PORT` 控制）。`/api` 由 Nginx 转发到后端，浏览器侧保持同源，所以 Cookie 与 CSRF 都能正常工作。加 `--wait` 可等待全部 healthcheck 通过后再返回。`docker-compose.local.yml` 是 Bitnami MinIO 镜像的 root 权限兼容层；若本机 `minio/minio` 标签确实是官方镜像，可只用主 compose 文件。

后端密钥（`DASHSCOPE_API_KEY` / `JWT_SECRET` / `MINERU_TOKEN`）仍从 `backend/.env` 读取；该文件缺失时容器照常启动（健康检查与产品列表可用），但对话与入库会因缺少密钥失败。容器内的 `DATABASE_URL` / `MILVUS_HOST` / `REDIS_URL` 已按服务名覆盖，并自动开启 `TRUST_PROXY_HEADERS`。

## 生产部署与 HTTPS

前端容器默认使用 HTTP 模板（本地开发足够）。对外部署时启用 HTTPS：

① 准备 TLS 证书（Let's Encrypt 或自有证书），放到 `deploy/certs/`：`fullchain.pem`、`privkey.pem`。该目录不入库。

② 在 `deploy/.env` 设置对外地址与证书目录：

```bash
TLS_CERT_DIR=./certs
HTTPS_ORIGIN=https://你的域名
FRONTEND_HTTP_PORT=80
FRONTEND_HTTPS_PORT=443
```

③ 用 HTTPS override 重建前端镜像并启动全栈。override 会把 Nginx 模板切换为 `nginx-https.conf`、挂载证书目录、后端开启安全 Cookie 并把 CSRF origins 限制为 `HTTPS_ORIGIN`：

```bash
cd deploy
docker compose --profile app -f docker-compose.yml -f docker-compose.local.yml -f docker-compose.https.yml up -d --build --wait
```

④ 上述 override 已自动开启安全 Cookie 并设置 CSRF origins；本地非容器部署时写入 `backend/.env`：

```bash
APP_ENV=production
COOKIE_SECURE=true
COOKIE_SAMESITE=lax
CSRF_ALLOWED_ORIGINS=https://你的域名
```

`APP_ENV=production` 时若 `JWT_SECRET` 仍为默认值，服务启动会直接报错，强制配置强随机密钥。

`nginx-https.conf` 已配置 TLS 1.2/1.3、HTTP 自动跳转 HTTPS、HSTS 与安全响应头（`X-Content-Type-Options` / `X-Frame-Options` / `Referrer-Policy`）。首次上线建议用 SSL Labs 等工具核验配置等级。

## 演示账号

| 账号 | 密码 | 说明 |
| --- | --- | --- |
| `demo` | `123456` | 种子用户，也可用邮箱 `demo@example.com` 登录 |
| 自行注册 | 自定义 | 登录弹窗可切换注册，注册后自动登录 |

认证采用 JWT + httpOnly Cookie，密码使用 argon2 哈希；后端从 Cookie 解析身份，不再信任客户端传入的用户 ID。安全加固（CSRF、令牌撤销、登录限流）见 `2026-12-05/P0认证改造说明.md`。

## 测试

```bash
cd backend
uv run pytest -q                 # 单元 + HTTP 契约（175 个用例，约 6 秒）
uv run ruff check .              # 后端 lint
uv run pytest -q -m integration   # 需要 TEST_DATABASE_URL，见下
```

覆盖范围（175 个用例 + 2 个集成用例）：

- 认证安全：JWT / CSRF / 登录限流（含 Redis 后端）/ 注册配额 / 对话配额 / argon2 并发闸门
- **HTTP 契约**：用 `main.create_app()` 装配真实路由与中间件，验证 401 / 403(CSRF) / 404(越权) / 422(输入校验) / 429(配额) 与 `X-Request-ID`
- 意图路由规则、RAG 检索与入库切换、章节专项检索、页码对齐、条款改写事实守卫、ChatService SSE 事件与 interrupt 语义、引用归属、方案归属隔离与投保出单、理赔报案重试、回答反馈（一票制/改评/撤销）、合规红线检测、Alembic 迁移链完整性

前端（93 个用例）：`MarkdownMessage` 渲染与引用角标、`additionalInfo` 归一化、`chat/shared` 方案推导、`api` 的 SSE 解析（含 `error` / `done` / `compliance_warning`）、路由与鉴权编排、产品对比选择与对比表、反馈按钮、打印视图。

**schema 漂移检查**（CI 的 integration job 会自动跑）：

```bash
# 需要一个已执行 deploy/postgres/init/*.sql 的库
TEST_DATABASE_URL=postgresql+asyncpg://postgres:postgres@127.0.0.1:5432/insurance_test \
  uv run pytest -q -m integration
```

它会断言「ORM 元数据与 init SQL 建出的真实库结构完全一致」（列/类型/外键/索引），并把注释差异排除在外。不设 `TEST_DATABASE_URL` 时这两个用例自动跳过，所以本地无数据库也能跑完整套件。

前端测试、类型检查、构建与 lint：

```bash
cd frontend
npm test          # Vitest + Testing Library（48 个用例）
npm run lint      # ESLint 9 flat config
npm run build     # tsc -b && vite build
```

前端用例覆盖：`MarkdownMessage` 的块级渲染/引用角标/链接白名单/高亮、`additionalInfo` 的三种载荷归一化、`chat/shared` 的方案与状态推导、`api` 的 SSE 事件解析与错误文案、以及路由与鉴权编排（未登录访问 `/advisor`、`/claims` 的回落与 404 页）。

## API 概览

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/health` | 健康检查 |
| POST | `/api/v1/auth/register` | 注册 |
| POST | `/api/v1/auth/login` | 登录 |
| POST | `/api/v1/auth/logout` | 登出（服务端撤销 token） |
| GET | `/api/v1/auth/me` | 当前用户 |
| GET | `/api/v1/products` | 产品列表，支持 `category` 过滤 |
| GET | `/api/v1/products/candidates` | 内部选品（`categories`、`premium_below`、`limit_per_category`） |
| GET | `/api/v1/chat-threads` | 当前用户的会话列表 |
| POST | `/api/v1/chat-threads` | 新建会话 |
| GET | `/api/v1/chat-threads/{id}/messages` | 会话历史（含引用与 interrupt） |
| PATCH | `/api/v1/chat-threads/{id}` | 重命名会话 |
| DELETE | `/api/v1/chat-threads/{id}` | 删除会话 |
| POST | `/api/v1/chat` | SSE 流式对话（发送 `decision` 恢复 interrupt） |
| GET | `/api/v1/insurance-plans/{id}` | 方案详情（含方案项列表与状态） |
| PATCH | `/api/v1/insurance-plans/{id}/items/{itemId}/insured` | 标记方案项已投保（幂等） |
| GET | `/api/v1/claims/policies` | 当前用户的保单列表 |
| GET | `/api/v1/claims` | 当前用户的理赔记录列表 |
| POST | `/api/v1/claims` | 理赔报案（生成理赔编号，状态 `submitted`） |
| GET | `/api/v1/claims/{id}` | 理赔详情 |
| POST | `/api/v1/feedback` | 对某条 AI 回答点赞/点踩（同一回答一票，重复提交视为改评） |
| DELETE | `/api/v1/feedback` | 撤销评价（幂等） |
| GET | `/api/v1/feedback/threads/{id}` | 该会话内当前用户的评价，用于刷新后恢复"已评"状态 |
| GET | `/api/v1/feedback/stats` | 近 N 天赞/踩计数与差评原因（评测脚本消费） |

所有状态变更请求需要 CSRF Token（前端自动携带）；认证接口失败返回统一错误码，限流触发返回 `429 RATE_LIMITED`。

限流分三类，都是「进程内计数 + 设置 `REDIS_URL` 后走 Redis 共享」：

| 场景 | 维度 | 默认阈值 | 配置项 |
| --- | --- | --- | --- |
| 登录失败锁定 | IP + 账号 | 5 次失败锁 15 分钟 | `LOGIN_MAX_FAILURES` / `LOGIN_LOCKOUT_MINUTES` |
| 注册 | IP | 5 次/小时 | `REGISTER_MAX_PER_HOUR` |
| 对话 | 用户 | 20 次/分钟、500 次/天 | `CHAT_REQUESTS_PER_MINUTE` / `CHAT_REQUESTS_PER_DAY` |

对话配额是成本保护：每次请求都会触发 LLM + 向量检索。设置 `REDIS_URL` 后多实例共享计数，这也是多实例部署的必需项。

对话请求体校验：`message`（≤4000 字）与 `decision`（只接受 `{action, reject_reason?}`）**必须且只能提供一个**，否则 `422`——空 JSON 不会再触发一次真实的模型调用。

`/chat` 的 SSE 事件类型：`message`（增量文本）、`additional_info`（条款引用，含 `clause_no` 与 `page_start`/`page_end`）、`interrupt`（待确认方案）、`compliance_warning`（回答命中合规红线，`{"rules": [...]}`）、`error`（模型侧失败，前端会展示提示）、`done`（`{"message_id": "..."}`，interrupt 流程为 `null`；前端用它给回答绑定反馈）。流内异常不会再「断流即静默」，后端会补发 `error` 事件后正常收尾。

理赔接口约定：归属完全从登录 Cookie 推导，所有查询强制带 `user_id` 过滤；报案仅允许对本人 `active` 状态的保单发起（否则 `404 POLICY_NOT_FOUND` / `409 POLICY_NOT_ACTIVE`），理赔编号按日期+序号生成，插入撞号时自动重试（最多 5 次）；访问他人理赔返回 `404 CLAIM_NOT_FOUND`。在对话中询问理赔时，`claim` 工作流节点会查询该用户的真实保单与历史报案并据此回复。

前端理赔页位于 `/claims`（`frontend/src/ClaimPage.tsx`）：保单列表仅对 `active` 保单开放报案按钮，报案弹窗提交后自动切换到理赔记录并展示报案号；入口分布在首页顶部「理赔服务」、首页横幅「在线报案」、顾问页与投保页 header，未登录点击会先完成登录再跳转。

方案接口的两条约定：

① **归属校验**：方案详情与投保标记都从登录 Cookie 推导用户身份，查询强制带 `user_id` 过滤。访问他人方案返回 `404 INSURANCE_PLAN_NOT_FOUND`，方案项不属于该方案返回 `404 INSURANCE_PLAN_ITEM_NOT_FOUND`，不泄露资源是否存在。

② **状态流转**：方案项只能从 `uninsured` 单向流转为 `insured`，重复标记幂等返回 200；方案状态由所有方案项推导——全部已投保为 `insured`，部分已投保为 `applying`，尚未投保为 `uninsured`。标记时对方案行加 `FOR UPDATE` 锁，避免并发重复更新。

③ **投保即出单**：方案项第一次从 `uninsured` 流转到 `insured` 时，会在同一事务里创建一条 `policies` 记录（保单号 `POL-YYYYMMDD-XXXXXXXX`，状态 `active`，生效时间为当前时刻），因此投保完成后能在理赔页查到这份新保单。重复点击不会重复出单。

`getInsurancePlan` 返回结构为 `{id, plan_name, status, items: [{id, product_id, status, ...}]}`，前端据此刷新方案项徽标。

## 可信度、合规与决策辅助

这一组功能围绕同一个问题：**让 AI 的回答可核验、可评价、不出红线。**

**① 引用定位（S-3）**：条款引用不再只给章节，还会带注册号与页码。页码在**检索时**用父块首/末句与 PDF 逐页文本做子串对齐（`rag/page_locator.py`），而不是入库时打标——LLM 改写会重排内容，入库标记容易失真；对齐对象是原始 PDF，天然免疫改写。对不齐就返回空，宁可缺省不可错标。注册号由 `scripts/extract_clause_no.py` 从条款首页提取、人工核对后写入 `products.clause_no`。

**② 免责专项检索（S-2）**：`query_product_clause` 支持 `section` 参数。问"什么情况不赔/除外责任/等待期"时，工具会传对应章节名，检索侧放大 4 倍召回→按 `section_path` 过滤→过滤为空时退回正文关键词直查，保证"问免责必答免责"。

**③ 回答反馈（S-1）**：每条 AI 回答可点赞/点踩（点踩可填一句话原因）。`(user_id, thread_id, message_id)` 唯一，重复提交视为改评、再次点击为撤销；反馈表冗余存 500 字回答快照，脱离 Checkpointer 也能复盘。`/feedback/stats` 直接给评测脚本消费。

**④ 合规护栏（S-5）**：流式回答结束后做红线词检测（承诺收益 / 保证赔付 / 绝对化用语）。命中即发 `compliance_warning` 事件给前端渲染提示条，并写 `compliance_events` 留痕。**定位是"提示 + 留痕"而不是拦截**——已流出的文本收不回，价值在提示用户与供运营审计调词表。

**⑤ 产品对比（S-4）**：首页可将最多 3 款产品加入对比，`localStorage` 只存 ID，加载时与接口返回求交集（下架自动剔除），并排表按险种/公司/参考保费/适合人群/亮点/说明/条款文件对比。

**⑥ PDF 导出（S-6）**：方案书与电子保单提供打印视图（`src/print/`），用浏览器「打印为 PDF」导出，不引入服务端渲染依赖；保单视图会按状态打水印（如「已过期」「演示件」）。

## 常见问题

① **条款问答没有引用 / 返回「没有查询到相关保险条款」**：先确认已执行第五步的 RAG 入库，并检查 Ollama 模型与 Milvus 容器状态。

② **前端登录报 CSRF 校验失败**：确认通过 `npm run dev` 访问（ Origin 为 `localhost:5173`），或把实际前端地址加入后端 `CSRF_ALLOWED_ORIGINS`。

③ **Milvus 容器起不来**：检查 MinIO 健康状态；Bitnami 镜像权限问题使用 `docker-compose.local.yml` 兼容层。

④ **登录限流误伤**：默认 5 次失败锁定 15 分钟；调试时可临时调小 `LOGIN_MAX_FAILURES` / `LOGIN_LOCKOUT_MINUTES` 并重启后端。

⑤ **P0/P1 改造记录**：`2026-12-05/代码评审与改进建议.md`、`2026-12-05/P0认证改造说明.md`。

## 已知边界

① 人工客服节点仍是占位实现；理赔报案与记录查询已接入前端理赔页，状态流转为只读。

② `claim` 分支只做本人保单查询与报案入库，未接外部理赔系统；`human_handoff` 分支未接真实工单系统。

③ 登录限流默认为进程内计数；设置 `REDIS_URL` 后改用 Redis 共享计数（compose 已内置 `redis` 服务），多实例部署时必须启用。登出会使该用户所有设备失效。

④ 数据库 schema：全量结构由 `deploy/postgres/init/*.sql` 在空数据卷首次启动时创建（含种子数据），服务启动时会自动为存量库打上 Alembic 基线。此后的增量变更请用 `alembic revision` 编写迁移并同步更新 init SQL，通过 `alembic upgrade head` 应用。`alembic revision --autogenerate` 只比对 `backend/migrations/schema_scope.py` 里 `OWNED_TABLES` 声明的表；**生成后需要手工删掉注释类操作**（alembic 会把 init SQL 的 `COMMENT ON` 理解成「删除注释」）。`backend/tests/test_schema_drift.py` 会在 CI 里强制结构一致。

⑤ 条款改写守卫是启发式校验（带单位数值多重集合 + 篇幅比例），能拦住金额/比例/期限被改和大幅删减，但不能证明语义完全等价；对法律文本零容忍的场景请设 `RAG_MARKDOWN_REWRITE=false`。

⑥ 跨库入库切换保证「要么旧版本可用、要么新版本可用」，但 Milvus 与 PostgreSQL 无法分布式事务；清理旧数据失败时只会残留孤儿子块，检索按 active 父块过滤不受影响。

⑦ 旧 Java 服务的 9 张遗留表（`orders` / `rate_*` / `premium_quotes` / `product_pricing_*` / `app_metadata`）已集中到 `deploy/postgres/init/99-legacy-schema.sql`，当前后端零引用；确认不需要时整个文件删除即可，说明见 `deploy/postgres/init/README.md`。

⑧ 跨域部署时 `TRUST_PROXY_HEADERS` 才可置为 `true`，且必须保证后端端口不直接暴露：客户端 IP 取自 `X-Forwarded-For` 的最右一跳（由最后一层代理追加），若前面还有一层未受控代理，取到的会是那一层的地址。

⑨ 前后端镜像与 TLS 编排已接入 `deploy/docker-compose.yml` 与 `deploy/docker-compose.https.yml`；HTTPS 模板包含 HSTS、严格 CSP 与 `Permissions-Policy`，证书由 `TLS_CERT_DIR` 挂载。若前面还有一层网关，需同步调整 `CSRF_ALLOWED_ORIGINS` 与 `X-Forwarded-Proto`。

⑩ 合规检测是**词表 + 正则**，不做否定语境分析（"没有稳赚不赔的保险"也会命中）；命中只提示不拦截，误报由前端措辞（"可能包含"）与人工抽检兜底。词表需按 `compliance_events` 抽检持续调整。

⑪ 页码对齐依赖 PDF 文本层：扫描件（无文本层）或切块跨页边界时可能对不齐，此时引用只显示章节与注册号，不显示页码。

⑫ PDF 导出是浏览器打印方案（`window.print` + `print.css`），不是服务端生成文件；需要"下载即得 PDF"时应改为服务端渲染。

⑬ `answer_feedback` 与 `compliance_events` 目前只有写入口和用户自助查询，没有运营侧的检索/看板界面——排查差评与红线条目仍需直接用 SQL 查库。
