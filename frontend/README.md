# frontend

React 18 + Vite + Ant Design 前端。

完整的项目说明、环境变量与启动步骤见仓库根目录的 [README.md](../README.md)。

## 本地开发

```bash
npm install
npm run dev
```

默认访问 `http://localhost:5173`，`/api` 请求代理到 `127.0.0.1:8001`。后端地址可通过 `.env.local` 中的 `VITE_BACKEND_HOST` / `VITE_BACKEND_PORT` 覆盖（参见 `.env.example`）。

## 构建

```bash
npm run build
```

产物在 `dist/`，由 `nginx.conf` 配置静态服务与 `/api` 反向代理。
