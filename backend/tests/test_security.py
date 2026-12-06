import jwt
import pytest

from core.config import DEFAULT_JWT_SECRET, Settings, settings
from core.exceptions import InvalidTokenError
from core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


def test_production_rejects_default_jwt_secret() -> None:
    with pytest.raises(ValueError, match="JWT_SECRET"):
        Settings(app_env="production", jwt_secret=DEFAULT_JWT_SECRET, _env_file=None)


def test_production_accepts_custom_jwt_secret() -> None:
    config = Settings(app_env="production", jwt_secret="x" * 32, _env_file=None)
    assert config.jwt_secret == "x" * 32


def test_dev_allows_default_jwt_secret() -> None:
    config = Settings(app_env="dev", _env_file=None)
    assert config.jwt_secret == DEFAULT_JWT_SECRET


def test_password_hash_uses_argon2_and_verifies() -> None:
    hashed = hash_password("correct horse battery staple")
    assert hashed.startswith("$argon2")
    assert verify_password("correct horse battery staple", hashed)
    assert not verify_password("wrong password", hashed)


def test_access_token_roundtrip() -> None:
    token = create_access_token(12345, 7)
    payload = decode_access_token(token)
    assert payload.user_id == 12345
    assert payload.token_version == 7


def test_legacy_token_without_version_defaults_to_zero() -> None:
    token = jwt.encode(
        {"sub": "1", "exp": 4102444800},
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )
    assert decode_access_token(token).token_version == 0


def test_tampered_token_rejected() -> None:
    token = create_access_token(1)
    tampered = token[:-3] + ("aaa" if token[-3:] != "aaa" else "bbb")
    with pytest.raises(InvalidTokenError):
        decode_access_token(tampered)


def test_expired_token_rejected() -> None:
    expired = jwt.encode(
        {"sub": "1", "exp": 1},
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )
    with pytest.raises(InvalidTokenError):
        decode_access_token(expired)


def test_token_signed_with_other_secret_rejected() -> None:
    foreign = jwt.encode(
        {"sub": "1", "exp": 4102444800},
        "a-completely-different-secret-for-testing-only",
        algorithm=settings.jwt_algorithm,
    )
    with pytest.raises(InvalidTokenError):
        decode_access_token(foreign)


def test_token_without_sub_rejected() -> None:
    token = jwt.encode(
        {"exp": 4102444800},
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )
    with pytest.raises(InvalidTokenError):
        decode_access_token(token)
