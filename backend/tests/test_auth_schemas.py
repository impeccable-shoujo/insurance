import pytest
from pydantic import ValidationError

from modules.user.schemas import LoginRequest, RegisterRequest


def test_register_request_accepts_valid_payload() -> None:
    data = RegisterRequest(
        username="alice_01",
        email="alice@example.com",
        password="secret123",
        display_name="Alice",
    )
    assert data.username == "alice_01"
    assert data.email == "alice@example.com"


@pytest.mark.parametrize(
    "payload",
    [
        {"username": "ab", "email": "a@b.com", "password": "secret123"},
        {"username": "bad name", "email": "a@b.com", "password": "secret123"},
        {"username": "alice", "email": "not-an-email", "password": "secret123"},
        {"username": "alice", "email": "a@b.com", "password": "123"},
    ],
)
def test_register_request_rejects_invalid_payload(payload: dict) -> None:
    with pytest.raises(ValidationError):
        RegisterRequest(**payload)


def test_login_request_requires_both_fields() -> None:
    with pytest.raises(ValidationError):
        LoginRequest(account="demo")
    with pytest.raises(ValidationError):
        LoginRequest(password="placeholder-for-validation-test")
