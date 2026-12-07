import ipaddress
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from core.config import settings
from core.exceptions import InvalidCredentialsError, InvalidTokenError, UnauthorizedError
from core.rate_limit import login_limiter, quota_limiter
from core.security import create_access_token, decode_access_token
from infra.database import get_session
from modules.user.dependencies import CurrentUserId, get_token_from_cookie
from modules.user.models import User
from modules.user.schemas import LoginRequest, RegisterRequest, UserResponse
from modules.user.service import UserService

router = APIRouter(prefix="/auth", tags=["认证接口"])


def get_user_service(session: Annotated[AsyncSession, Depends(get_session)]) -> UserService:
    return UserService(session)


def _is_ip(value: str) -> bool:
    try:
        ipaddress.ip_address(value)
    except ValueError:
        return False
    return True


def client_ip(request: Request) -> str:
    """解析客户端 IP。

    X-Forwarded-For 是「客户端可伪造 + 代理逐跳追加」的链，只有最后一跳由我们信任的
    反向代理写入，因此取最右值；同时校验必须是合法 IP，避免伪造值进入限流 key。
    多级代理时应取「受信代理层数」对应的位置，或改用 PROXY protocol。
    """
    if settings.trust_proxy_headers:
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            candidate = forwarded.rsplit(",", 1)[-1].strip()
            if _is_ip(candidate):
                return candidate
    if request.client is not None and request.client.host:
        return request.client.host
    return "unknown"


def set_access_token_cookie(response: Response, user: User) -> None:
    response.set_cookie(
        key=settings.access_token_cookie,
        value=create_access_token(user.id, user.token_version),
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        max_age=settings.access_token_expire_minutes * 60,
        path="/",
    )


@router.post("/register", response_model=UserResponse, status_code=201)
async def register(
    body: RegisterRequest,
    request: Request,
    response: Response,
    service: Annotated[UserService, Depends(get_user_service)],
) -> UserResponse:
    await quota_limiter.hit(
        f"register:{client_ip(request)}",
        limit=settings.register_max_per_hour,
        window_seconds=3600,
    )
    user = await service.register(body)
    set_access_token_cookie(response, user)
    return UserResponse.model_validate(user)


@router.post("/login", response_model=UserResponse)
async def login(
    body: LoginRequest,
    request: Request,
    response: Response,
    service: Annotated[UserService, Depends(get_user_service)],
) -> UserResponse:
    limiter_key = (client_ip(request), body.account.lower())
    await login_limiter.check(limiter_key)
    try:
        user = await service.authenticate(body.account, body.password)
    except InvalidCredentialsError:
        await login_limiter.record_failure(limiter_key)
        raise
    await login_limiter.record_success(limiter_key)
    set_access_token_cookie(response, user)
    return UserResponse.model_validate(user)


@router.post("/logout")
async def logout(
    request: Request,
    response: Response,
    service: Annotated[UserService, Depends(get_user_service)],
) -> dict[str, str]:
    token = get_token_from_cookie(request)
    if token:
        try:
            payload = decode_access_token(token)
        except InvalidTokenError:
            pass
        else:
            user = await service.get_by_id(payload.user_id)
            if user is not None and user.token_version == payload.token_version:
                await service.invalidate_tokens(payload.user_id)
    response.delete_cookie(
        key=settings.access_token_cookie,
        path="/",
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
    )
    return {"message": "已退出登录"}


@router.get("/me", response_model=UserResponse)
async def current_user(
    user_id: CurrentUserId,
    service: Annotated[UserService, Depends(get_user_service)],
) -> UserResponse:
    user = await service.get_by_id(user_id)
    if user is None:
        raise UnauthorizedError()
    return UserResponse.model_validate(user)
