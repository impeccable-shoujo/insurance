"""请求级上下文：为每个 HTTP 请求生成/透传 request-id，并记录一条访问日志。

配合 `core.logging` 里的 `merge_contextvars`，同一请求内的所有日志（包括 LLM 调用）
都会带上 `request_id`，这是排查「这次回答为什么是这样」的最小前提。
"""

import time
import uuid

import structlog
from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from core.logging import get_logger

REQUEST_ID_HEADER = "x-request-id"

logger = get_logger(__name__)


def _resolve_request_id(scope: Scope) -> str:
    for name, value in scope.get("headers", []):
        if name == REQUEST_ID_HEADER.encode("latin-1"):
            candidate = value.decode("latin-1").strip()
            # 只接受可打印的短字符串，避免把异常内容写进日志与响应头
            if 0 < len(candidate) <= 64 and candidate.isascii() and candidate.isprintable():
                return candidate
    return uuid.uuid4().hex


class RequestContextMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = _resolve_request_id(scope)
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=request_id)

        started_at = time.perf_counter()
        status_code = {"value": 500}

        async def send_with_request_id(message: Message) -> None:
            if message["type"] == "http.response.start":
                status_code["value"] = message["status"]
                headers = MutableHeaders(scope=message)
                headers[REQUEST_ID_HEADER] = request_id
            await send(message)

        try:
            await self.app(scope, receive, send_with_request_id)
        finally:
            duration_ms = round((time.perf_counter() - started_at) * 1000, 1)
            logger.info(
                "http request",
                method=scope.get("method"),
                path=scope.get("path"),
                status=status_code["value"],
                duration_ms=duration_ms,
            )
            structlog.contextvars.clear_contextvars()