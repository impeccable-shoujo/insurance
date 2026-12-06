from datetime import datetime, timedelta, timezone
from typing import NamedTuple

import jwt
from pwdlib import PasswordHash

from core.config import settings
from core.exceptions import InvalidTokenError

password_hash = PasswordHash.recommended()


class AccessTokenPayload(NamedTuple):
    user_id: int
    token_version: int


def hash_password(plain: str) -> str:
    return password_hash.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    return password_hash.verify(plain, hashed)


def create_access_token(user_id: int, token_version: int = 0) -> str:
    now = datetime.now(timezone.utc)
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
