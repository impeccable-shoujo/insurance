from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from core.exceptions import ApplicationError
from core.logging import get_logger

logger = get_logger(__name__)


async def application_error_handler(request: Request, exc: ApplicationError) -> JSONResponse:
    """把业务异常统一转成 `{code, message}`。

    单独成文件是为了让「应用装配」只有一处：main.py 与测试都注册同一个处理器，
    避免测试里出现「异常直接抛出、状态码对不上」的假阴性。
    """
    logger.error("business error", path=str(request.url), code=exc.code, message=exc.message)
    return JSONResponse(
        status_code=exc.status_code,
        content={"code": exc.code, "message": exc.message},
    )


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(ApplicationError, application_error_handler)