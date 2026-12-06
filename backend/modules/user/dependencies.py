from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from core.config import settings
from core.exceptions import InvalidTokenError, UnauthorizedError
from core.security import decode_access_token
from infra.database import get_session
from modules.user.repository import UserRepository


def get_token_from_cookie(request: Request) -> str | None:
    return request.cookies.get(settings.access_token_cookie)


async def get_current_user_id(
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> int:
    token = get_token_from_cookie(request)
    if not token:
        raise UnauthorizedError()
    payload = decode_access_token(token)
    user = await UserRepository(session).find_by_id(payload.user_id)
    if user is None:
        raise UnauthorizedError()
    if user.token_version != payload.token_version:
        raise InvalidTokenError()
    return user.id


CurrentUserId = Annotated[int, Depends(get_current_user_id)]
