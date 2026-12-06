from types import SimpleNamespace

import pytest
from fastapi import Request

from core.exceptions import InvalidTokenError, UnauthorizedError
from core.security import create_access_token
from modules.user.dependencies import get_current_user_id


def make_request(cookie_value: str | None) -> Request:
    headers = [(b"cookie", f"access_token={cookie_value}".encode())] if cookie_value else []
    return Request({"type": "http", "method": "GET", "path": "/", "headers": headers})


class FakeRepository:
    def __init__(self, user_id: int | None, token_version: int = 0) -> None:
        self.user_id = user_id
        self.token_version = token_version

    async def find_by_id(self, user_id: int):
        if self.user_id == user_id:
            return SimpleNamespace(id=user_id, token_version=self.token_version)
        return None


@pytest.mark.asyncio
async def test_missing_cookie_rejected() -> None:
    with pytest.raises(UnauthorizedError):
        await get_current_user_id(make_request(None), object())


@pytest.mark.asyncio
async def test_invalid_token_rejected(monkeypatch) -> None:
    with pytest.raises(UnauthorizedError):
        await get_current_user_id(make_request("garbage-token"), object())


@pytest.mark.asyncio
async def test_valid_token_with_existing_user(monkeypatch) -> None:
    monkeypatch.setattr(
        "modules.user.dependencies.UserRepository",
        lambda session: FakeRepository(user_id=42),
    )
    token = create_access_token(42, 0)
    user_id = await get_current_user_id(make_request(token), object())
    assert user_id == 42


@pytest.mark.asyncio
async def test_stale_token_version_rejected(monkeypatch) -> None:
    monkeypatch.setattr(
        "modules.user.dependencies.UserRepository",
        lambda session: FakeRepository(user_id=42, token_version=3),
    )
    token = create_access_token(42, 2)
    with pytest.raises(InvalidTokenError):
        await get_current_user_id(make_request(token), object())


@pytest.mark.asyncio
async def test_valid_token_with_deleted_user_rejected(monkeypatch) -> None:
    monkeypatch.setattr(
        "modules.user.dependencies.UserRepository",
        lambda session: FakeRepository(user_id=99),
    )
    token = create_access_token(42)
    with pytest.raises(UnauthorizedError):
        await get_current_user_id(make_request(token), object())
