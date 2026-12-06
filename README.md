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

## 目录结构

```text
hm-insurance/
├── backend/
│   ├── agents/          # 意图路由、顾问子图、工具与 interrupt 确认
│   ├── core/            # 配置、安全（JWT/CSRF/限流）、LLM、异常、日志
│   ├── infra/           # 数据库连接、LangGraph checkpointer
│   ├── modules/         # user / chat / chat_thread / product / insurance_plan / claim
│   ├── rag/             # 条款入库 pipeline、父子块检索
│   ├── scripts/         # RAG 入库与演示账号修复脚本
│   ├── data/raw/kb/     # 保险条款 PDF
│   ├── notebooks/       # day05~day09 教学实验
│   └── tests/           # pytest 自动化测试
├── deploy/              # docker-compose 与 Postgres 初始化 SQL
├── frontend/            # React 前端
│   ├── src/chat/        # 顾问页组件：会话列表、消息、产品/保单卡片、方案确认、条款抽屉
│   └── src/styles/      # 分域样式：base / chat / application / claim / responsive
└── 2026-12-05/          # 代码评审与改造说明文档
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

脚本会遍历所有产品，解析 `data/raw/kb/` 下对应 PDF，用 LLM 修正 Markdown 后切块，写入 Milvus（子块）和 PostgreSQL（父块）。LLM 输出只有通过与原文的金额/比例/期限事实校验才会采用，否则回退原始解析文本；`RAG_MARKDOWN_REWRITE=false` 可完全关闭改写。

入库以 PostgreSQL 的 `rag_ingest_state` 表为切换点：新父块与新子块全部写入后才把 `active_parent_ids` 切到新版本，检索只返回当前 active 的父块；中途失败会回滚新父块并标记 `failed`，旧版本继续可用，最后清理旧版本数据。

## 生产部署与 HTTPS

前端容器默认使用 HTTP 模板（本地开发足够）。对外部署时启用 HTTPS：

① 准备 TLS 证书（Let's Encrypt 或自有证书），放到 `deploy/certs/`：`fullchain.pem`、`privkey.pem`。该目录不入库。

② 用 HTTPS 模板构建镜像：

```bash
cd frontend
docker build --build-arg NGINX_CONF=nginx-https.conf -t hm-insurance-frontend .
```

③ 启动容器时挂载证书并映射到 443：

```bash
docker run -d -p 443:443 \
  -v $(pwd)/deploy/certs:/etc/nginx/certs:ro \
  -e BACKEND_HOST=<后端地址> -e BACKEND_PORT=8001 \
  hm-insurance-frontend
```

④ 后端同步开启安全 Cookie 与 origins（写入 `backend/.env`）：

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
uv run pytest -q
```

当前覆盖（91 个用例）：认证安全、JWT/CSRF/限流（含 Redis 后端）、意图路由规则、RAG 检索与入库切换、条款改写事实守卫、ChatService SSE 事件与 interrupt 语义、方案归属隔离、理赔报案、Alembic 迁移链完整性。测试不要求真实 API Key 或数据库连接（外部依赖通过 mock 注入）。

前端类型检查与构建：

```bash
cd frontend
npm run build
```

## API 概览

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/health` | 健康检查 |
| POST | `/api/v1/auth/register` | 注册 |
| POST | `/api/v1/auth/login` | 登录 |
| POST | `/api/v1/auth/logout` | 登出（服务端撤销 token） |
| GET | `/api/v1/auth/me` | 当前用户 |
| GET | `/api/v1/products` | 产品列表，支持 `category` 过滤 |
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

所有状态变更请求需要 CSRF Token（前端自动携带）；认证接口失败返回统一错误码，限流触发返回 `429 RATE_LIMITED`。

理赔接口约定：归属完全从登录 Cookie 推导，所有查询强制带 `user_id` 过滤；报案仅允许对本人 `active` 状态的保单发起（否则 `404 POLICY_NOT_FOUND` / `409 POLICY_NOT_ACTIVE`），理赔编号按日期+序号自动生成且防重；访问他人理赔返回 `404 CLAIM_NOT_FOUND`。在对话中询问理赔时，`claim` 工作流节点会查询该用户的真实保单与历史报案并据此回复。

前端理赔页位于 `/claims`（`frontend/src/ClaimPage.tsx`）：保单列表仅对 `active` 保单开放报案按钮，报案弹窗提交后自动切换到理赔记录并展示报案号；入口分布在首页顶部「理赔服务」、首页横幅「在线报案」、顾问页与投保页 header，未登录点击会先完成登录再跳转。

方案接口的两条约定：

① **归属校验**：方案详情与投保标记都从登录 Cookie 推导用户身份，查询强制带 `user_id` 过滤。访问他人方案返回 `404 INSURANCE_PLAN_NOT_FOUND`，方案项不属于该方案返回 `404 INSURANCE_PLAN_ITEM_NOT_FOUND`，不泄露资源是否存在。

② **状态流转**：方案项只能从 `uninsured` 单向流转为 `insured`，重复标记幂等返回 200；方案状态由所有方案项推导——全部已投保为 `insured`，部分已投保为 `applying`，尚未投保为 `uninsured`。标记时对方案行加 `FOR UPDATE` 锁，避免并发重复更新。

`getInsurancePlan` 返回结构为 `{id, plan_name, status, items: [{id, product_id, status, ...}]}`，前端据此刷新方案项徽标。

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

④ 数据库 schema：全量结构由 `deploy/postgres/init/*.sql` 在空数据卷首次启动时创建（含种子数据）；服务启动时会自动为存量库打上 Alembic 基线。此后的增量变更请用 `alembic revision` 编写迁移并同步更新 init SQL，通过 `alembic upgrade head` 应用。

⑤ 条款改写守卫是启发式校验（带单位数值多重集合 + 篇幅比例），能拦住金额/比例/期限被改和大幅删减，但不能证明语义完全等价；对法律文本零容忍的场景请设 `RAG_MARKDOWN_REWRITE=false`。

⑥ 跨库入库切换保证「要么旧版本可用、要么新版本可用」，但 Milvus 与 PostgreSQL 无法分布式事务；清理旧数据失败时只会残留孤儿子块，检索按 active 父块过滤不受影响。
