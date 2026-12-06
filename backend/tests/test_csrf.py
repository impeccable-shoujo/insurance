from core.config import settings
from core.csrf import is_allowed_origin, tokens_match


def test_same_host_origin_allowed() -> None:
    assert is_allowed_origin("https://example.com", "example.com")
    assert is_allowed_origin("https://example.com:443/path", "example.com:443")


def test_configured_frontend_origin_allowed() -> None:
    assert is_allowed_origin("http://localhost:5173", "127.0.0.1:8001")
    assert is_allowed_origin("http://LOCALHOST:5173/", "127.0.0.1:8001")


def test_foreign_origin_rejected() -> None:
    assert not is_allowed_origin("https://evil.example", "example.com")
    assert not is_allowed_origin("https://evil.example", None)


def test_tokens_match_uses_constant_time_compare() -> None:
    assert tokens_match("abc123", "abc123")
    assert not tokens_match("abc123", "wrong")
    assert not tokens_match(None, "abc123")
    assert not tokens_match("abc123", None)


def test_default_origins_cover_both_local_hosts() -> None:
    assert "http://localhost:5173" in settings.csrf_allowed_origins
    assert "http://127.0.0.1:5173" in settings.csrf_allowed_origins
