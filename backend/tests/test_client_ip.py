"""client_ip 的解析规则：X-Forwarded-For 只信任最后一跳（P0-1）。"""

from starlette.requests import Request

import modules.user.router as user_router
from modules.user.router import client_ip


def make_request(headers: dict[str, str] | None = None, client: tuple[str, int] | None = ("10.0.0.9", 1234)) -> Request:
    raw_headers = [
        (key.lower().encode("latin-1"), value.encode("latin-1"))
        for key, value in (headers or {}).items()
    ]
    scope: dict = {"type": "http", "headers": raw_headers, "method": "POST", "path": "/"}
    if client is not None:
        scope["client"] = client
    return Request(scope)


def test_prefers_socket_address_without_trusted_proxy(monkeypatch) -> None:
    monkeypatch.setattr(user_router.settings, "trust_proxy_headers", False)
    request = make_request({"x-forwarded-for": "1.2.3.4"})

    assert client_ip(request) == "10.0.0.9"


def test_uses_forwarded_header_when_single_hop(monkeypatch) -> None:
    monkeypatch.setattr(user_router.settings, "trust_proxy_headers", True)
    request = make_request({"x-forwarded-for": "203.0.113.7"})

    assert client_ip(request) == "203.0.113.7"


def test_takes_rightmost_value_not_client_supplied_one(monkeypatch) -> None:
    """客户端可以随意伪造 XFF 左侧内容，只有代理追加的最右一跳可信。"""
    monkeypatch.setattr(user_router.settings, "trust_proxy_headers", True)
    request = make_request({"x-forwarded-for": "1.2.3.4, 203.0.113.7"})

    assert client_ip(request) == "203.0.113.7"


def test_ignores_non_ip_forwarded_value(monkeypatch) -> None:
    monkeypatch.setattr(user_router.settings, "trust_proxy_headers", True)
    request = make_request({"x-forwarded-for": "not-an-ip"})

    assert client_ip(request) == "10.0.0.9"


def test_ignores_empty_forwarded_value(monkeypatch) -> None:
    monkeypatch.setattr(user_router.settings, "trust_proxy_headers", True)
    request = make_request({"x-forwarded-for": "   "})

    assert client_ip(request) == "10.0.0.9"


def test_falls_back_to_unknown_without_client(monkeypatch) -> None:
    monkeypatch.setattr(user_router.settings, "trust_proxy_headers", False)

    assert client_ip(make_request(client=None)) == "unknown"