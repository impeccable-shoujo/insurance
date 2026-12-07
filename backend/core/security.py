import asyncio
from datetime import UTC, datetime, timedelta
from functools import cache
from typing import NamedTuple

import jwt
from pwdlib import PasswordHash

from core.config import settings
from core.exceptions import InvalidTokenError

password_hash = PasswordHash.recommended()

# argon2 是 CPU 密集型操作（默认 m=64MB, t=3, p=4），直接在事件循环里执行会阻塞
# 其他请求；这里用线程池 + 信号量把它限制在可控的并发上限内。
_hash_gate = asyncio.Semaphore(settings.password_hash_concurrency)


class AccessTokenPayload(NamedTuple):
    user_id: int
    token_version: int


def hash_password(plain: str) -> str:
    return password_hash.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    return password_hash.verify(plain, hashed)


async def hash_password_async(plain: str) -> str:
    async with _hash_gate:
        return await asyncio.to_thread(hash_password, plain)


async def verify_password_async(plain: str, hashed: str) -> bool:
    async with _hash_gate:
        return await asyncio.to_thread(verify_password, plain, hashed)


@cache
def dummy_password_hash() -> str:
    """用于「账号不存在」分支的等时校验，避免用响应耗时枚举账号。"""
    return hash_password("hm-insurance-dummy-password-for-timing")


def create_access_token(user_id: int, token_version: int = 0) -> str:
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "tv": token_version,
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_expire_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> AccessTokenPayload:
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=[settings.jwt_algorithm],
            options={"require": ["exp", "sub"]},
        )
        return AccessTokenPayload(
            user_id=int(payload["sub"]),
            token_version=int(payload.get("tv", 0)),
        )
    except (jwt.PyJWTError, ValueError, TypeError, KeyError) as exc:
        raise InvalidTokenError from exc
