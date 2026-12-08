import asyncio
import sys
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI

from agents.orchestrator import init_insurance_orchestrator
from core.config import settings
from core.csrf import CSRFMiddleware
from core.errors import register_exception_handlers
from core.logging import get_logger
from core.middleware import RequestContextMiddleware
from core.rate_limit import login_limiter, quota_limiter
from infra.checkpointer import close_checkpointer, init_checkpointer
from infra.database import close_db, init_db
from modules.chat.router import router as chat_router
from modules.chat_thread.router import router as chat_thread_router
from modules.claim.router import router as claim_router
from modules.feedback.router import router as feedback_router
from modules.insurance_plan.router import router as insurance_plan_router
from modules.product.router import router as product_router
from modules.user.router import router as auth_router

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    # rag 模块懒加载：Embedding / VectorStore / Pipeline / Retriever 首次使用时才初始化
    from rag import close_rag

    checkpointer = await init_checkpointer()
    app.state.agent = init_insurance_orchestrator(checkpointer)
    logger.info("service started", app=settings.app_name, port=settings.app_port)
    try:
        yield
    finally:
        logger.info("service stopping")
        await login_limiter.close()
        await quota_limiter.close()
        close_rag()
        await close_checkpointer()
        await close_db()


def create_app(*, with_lifespan: bool = True) -> FastAPI:
    """装配应用。

    抽成工厂函数的唯一目的是让集成测试能拿到「和线上完全一样」的路由、中间件与
    异常处理，但不触发 lifespan（不连数据库/不建 checkpointer）。
    """
    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        lifespan=lifespan if with_lifespan else None,
    )
    # 后添加的中间件在最外层：request-id 需要包住 CSRF 拒绝等所有响应
    app.add_middleware(CSRFMiddleware)
    app.add_middleware(RequestContextMiddleware)

    app.include_router(product_router, prefix="/api/v1")
    app.include_router(auth_router, prefix="/api/v1")
    app.include_router(chat_thread_router, prefix="/api/v1")
    app.include_router(insurance_plan_router, prefix="/api/v1")
    app.include_router(claim_router, prefix="/api/v1")
    app.include_router(feedback_router, prefix="/api/v1")
    app.include_router(chat_router, prefix="/api/v1")

    register_exception_handlers(app)

    @app.get("/health")
    @app.get("/api/v1/health")
    async def health() -> dict[str, str]:
        return {"status": "ok", "app": settings.app_name}

    return app


app = create_app()


if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host=settings.app_host,
        port=settings.app_port,
        reload=False,
        loop="asyncio:SelectorEventLoop" if sys.platform == "win32" else "auto",
    )