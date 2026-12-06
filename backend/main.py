import asyncio
import sys
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from agents.orchestrator import init_insurance_orchestrator
from core.config import settings
from core.csrf import CSRFMiddleware
from core.exceptions import ApplicationError
from core.logging import get_logger
from core.rate_limit import login_limiter
from infra.checkpointer import close_checkpointer, init_checkpointer
from infra.database import close_db, init_db
from modules.chat.router import router as chat_router
from modules.claim.router import router as claim_router
from modules.chat_thread.router import router as chat_thread_router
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
        close_rag()
        await close_checkpointer()
        await close_db()


app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan)
app.add_middleware(CSRFMiddleware)
app.include_router(product_router, prefix="/api/v1")
app.include_router(auth_router, prefix="/api/v1")
app.include_router(chat_thread_router, prefix="/api/v1")
app.include_router(insurance_plan_router, prefix="/api/v1")
app.include_router(claim_router, prefix="/api/v1")
app.include_router(chat_router, prefix="/api/v1")


@app.exception_handler(ApplicationError)
async def handle_application_error(request: Request, exc: ApplicationError) -> JSONResponse:
    logger.error("business error", path=str(request.url), code=exc.code, message=exc.message)
    return JSONResponse(
        status_code=exc.status_code,
        content={"code": exc.code, "message": exc.message},
    )


@app.get("/health")
@app.get("/api/v1/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "app": settings.app_name}


if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host=settings.app_host,
        port=settings.app_port,
        reload=False,
        loop="asyncio:SelectorEventLoop" if sys.platform == "win32" else "auto",
    )
