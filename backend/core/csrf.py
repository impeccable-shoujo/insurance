import secrets
from urllib.parse import urlsplit

from starlette.datastructures import MutableHeaders
from starlette.requests import Request
from starlette.responses import JSONResponse

from core.config import settings

UNSAFE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


def allowed_origins() -> set[str]:
    return {
        origin.strip().rstrip("/").lower()
        for origin in settings.csrf_allowed_origins.split(",")
        if origin.strip()
    }


def is_allowed_origin(origin: str, host: str | None) -> bool:
    candidate = origin.strip().rstrip("/").lower()
    if candidate in allowed_origins():
        return True
    if not host:
        return False
    return urlsplit(candidate).netloc.lower() == host.lower()


def tokens_match(cookie_token: str | None, header_token: str | None) -> bool:
    if not cookie_token or not header_token:
        return False
    return secrets.compare_digest(cookie_token, header_token)


class CSRFMiddleware:
    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request = Request(scope, receive)
        cookie_token = request.cookies.get(settings.csrf_cookie_name)
        issue_cookie = cookie_token is None

        if request.method in UNSAFE_METHODS:
            origin = request.headers.get("origin")
            referer = request.headers.get("referer")
            if origin or referer:
                if not is_allowed_origin(origin or referer, request.headers.get("host")):
                    await self.reject(scope, receive, send)
                    return
            elif not tokens_match(cookie_token, request.headers.get(settings.csrf_header_name)):
                await self.reject(scope, receive, send)
                return

        async def send_with_cookie(message) -> None:
            if issue_cookie and message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers.append(
                    "set-cookie",
                    f"{settings.csrf_cookie_name}={secrets.token_urlsafe(32)}; "
                    f"Path=/; SameSite={settings.cookie_samesite}; "
                    f"{'Secure; ' if settings.cookie_secure else ''}"
                    f"Max-Age={settings.access_token_expire_minutes * 60}",
                )
            await send(message)

        await self.app(scope, receive, send_with_cookie)

    @staticmethod
    async def reject(scope, receive, send) -> None:
        response = JSONResponse(
            status_code=403,
            content={"code": "CSRF_REJECTED", "message": "请求来源校验失败"},
        )
        await response(scope, receive, send)
