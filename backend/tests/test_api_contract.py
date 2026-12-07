"""HTTP 层的契约测试（P2-6）。

这里不连数据库：session 与身份依赖都用 `dependency_overrides` 替换成假实现，
覆盖的是「中间件 + 路由装配 + 校验 + 状态码」这一层——也就是改了容易 500 的地方。

真库/真 Milvus 的行为由 `test_schema_drift.py`（-m integration）负责。
"""

from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

import pytest
import pytest_asyncio
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from core.exceptions import QuotaExceededError
from infra.database import get_session
from modules.insurance_plan.exceptions import InsurancePlanNotFoundError
from modules.user.dependencies import get_current_user_id

CURRENT_USER_ID = 7


class FakeSession:
    async def commit(self) -> None:
        return None


async def fake_session() -> AsyncIterator[FakeSession]:
    yield FakeSession()


async def fake_current_user_id() -> int:
    return CURRENT_USER_ID


class FakeAgent:
    async def astream_events(self, *args: Any, **kwargs: Any):
        raise AssertionError("SSE 事件循环不应在本测试中被真正执行")

    async def aget_state(self, config: dict) -> Any:
        raise AssertionError("历史接口不应直接读 checkpointer")


class FakeThreadService:
    def __init__(self) -> None:
        self.created: list[tuple[int, str]] = []

    async def add(self, user_id: int, title: str):
        self.created.append((user_id, title))
        return {
            "id": uuid4(),
            "user_id": user_id,
            "title": title,
            "created_at": datetime.now(UTC),
            "updated_at": datetime.now(UTC),
        }

    async def list_by_user(self, user_id: int) -> list:
        return []


class FakePlanService:
    async def get_owned_plan(self, plan_id: UUID, user_id: int):
        raise InsurancePlanNotFoundError

    async def list_plan_items(self, plan_id: UUID) -> list:
        return []

    async def mark_item_insured(self, plan_id: UUID, item_id: UUID, user_id: int):
        raise InsurancePlanNotFoundError


def build_app(*, authenticated: bool = True) -> FastAPI:
    """复用 main.create_app（真实路由 + 中间件 + 异常处理），只替换 I/O 依赖。"""
    from main import create_app

    app = create_app(with_lifespan=False)
    app.state.agent = FakeAgent()

    from modules.chat_thread.router import get_service as get_thread_service
    from modules.insurance_plan.router import get_service as get_plan_service

    app.dependency_overrides[get_session] = fake_session
    app.dependency_overrides[get_thread_service] = lambda: FakeThreadService()
    app.dependency_overrides[get_plan_service] = lambda: FakePlanService()
    if authenticated:
        app.dependency_overrides[get_current_user_id] = fake_current_user_id
    return app


@pytest.fixture
def app() -> FastAPI:
    return build_app()


@pytest.fixture
def anon_app() -> FastAPI:
    return build_app(authenticated=False)


@pytest_asyncio.fixture
async def client(app: FastAPI) -> AsyncIterator[AsyncClient]:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as http_client:
        yield http_client


@pytest_asyncio.fixture
async def anon_client(anon_app: FastAPI) -> AsyncIterator[AsyncClient]:
    transport = ASGITransport(app=anon_app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as http_client:
        yield http_client


@pytest.mark.asyncio
async def test_missing_cookie_returns_401(anon_client: AsyncClient) -> None:
    response = await anon_client.get("/api/v1/chat-threads")

    assert response.status_code == 401
    assert response.json()["code"] == "UNAUTHORIZED"


@pytest.mark.asyncio
async def test_csrf_rejects_mutation_without_origin_or_token(client: AsyncClient) -> None:
    """无 Origin/Referer 且无 X-CSRF-Token 时，状态变更请求必须被中间件拦下。"""
    response = await client.post("/api/v1/chat-threads", json={"title": "新会话"})

    assert response.status_code == 403
    assert response.json()["code"] == "CSRF_REJECTED"


@pytest.mark.asyncio
async def test_csrf_rejects_foreign_origin(client: AsyncClient) -> None:
    response = await client.post(
        "/api/v1/chat-threads",
        json={"title": "新会话"},
        headers={"Origin": "http://evil.example"},
    )

    assert response.status_code == 403
    assert response.json()["code"] == "CSRF_REJECTED"


@pytest.mark.asyncio
async def test_csrf_accepts_same_origin(client: AsyncClient) -> None:
    response = await client.post(
        "/api/v1/chat-threads",
        json={"title": "新会话"},
        headers={"Origin": "http://testserver"},
    )

    assert response.status_code == 200
    assert response.json()["title"] == "新会话"


@pytest.mark.asyncio
async def test_csrf_accepts_matching_double_submit_token(client: AsyncClient) -> None:
    client.cookies.set("csrf_token", "token-value")

    response = await client.post(
        "/api/v1/chat-threads",
        json={"title": "命名会话"},
        headers={"X-CSRF-Token": "token-value"},
    )

    assert response.status_code == 200


@pytest.mark.asyncio
async def test_csrf_rejects_mismatched_double_submit_token(client: AsyncClient) -> None:
    client.cookies.set("csrf_token", "token-value")

    response = await client.post(
        "/api/v1/chat-threads",
        json={"title": "命名会话"},
        headers={"X-CSRF-Token": "another-value"},
    )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_chat_rejects_empty_payload(client: AsyncClient) -> None:
    response = await client.post(
        "/api/v1/chat",
        json={"thread_id": str(uuid4())},
        headers={"Origin": "http://testserver"},
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_chat_rejects_message_and_decision_together(client: AsyncClient) -> None:
    response = await client.post(
        "/api/v1/chat",
        json={"thread_id": str(uuid4()), "message": "你好", "decision": {"action": "approve"}},
        headers={"Origin": "http://testserver"},
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_chat_rejects_overlong_message(client: AsyncClient) -> None:
    response = await client.post(
        "/api/v1/chat",
        json={"thread_id": str(uuid4()), "message": "x" * 5000},
        headers={"Origin": "http://testserver"},
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_chat_returns_429_when_quota_exceeded(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from modules.chat import router as chat_router_module

    async def deny(*args: Any, **kwargs: Any) -> None:
        raise QuotaExceededError()

    monkeypatch.setattr(chat_router_module.quota_limiter, "hit", deny)

    response = await client.post(
        "/api/v1/chat",
        json={"thread_id": str(uuid4()), "message": "你好"},
        headers={"Origin": "http://testserver"},
    )

    assert response.status_code == 429
    assert response.json()["code"] == "RATE_LIMITED"


@pytest.mark.asyncio
async def test_foreign_plan_returns_404(client: AsyncClient) -> None:
    response = await client.get(f"/api/v1/insurance-plans/{uuid4()}")

    assert response.status_code == 404
    assert response.json()["code"] == "INSURANCE_PLAN_NOT_FOUND"


@pytest.mark.asyncio
async def test_foreign_plan_item_returns_404(client: AsyncClient) -> None:
    response = await client.patch(
        f"/api/v1/insurance-plans/{uuid4()}/items/{uuid4()}/insured",
        headers={"Origin": "http://testserver"},
    )

    assert response.status_code == 404


def test_main_app_registers_expected_routes() -> None:
    """main.py 的路由装配不能漏掉任何模块（历史上就漏过 insurance_plan）。"""
    from main import app as main_app

    paths = set(main_app.openapi()["paths"])
    assert {
        "/health",
        "/api/v1/health",
        "/api/v1/auth/login",
        "/api/v1/auth/register",
        "/api/v1/products",
        "/api/v1/chat-threads",
        "/api/v1/chat",
        "/api/v1/insurance-plans/{plan_id}",
        "/api/v1/claims",
        "/api/v1/claims/policies",
    } <= paths


@pytest.mark.asyncio
async def test_request_id_is_echoed_and_generated(client: AsyncClient) -> None:
    generated = await client.get("/api/v1/chat-threads")
    assert generated.headers["X-Request-ID"]

    echoed = await client.get(
        "/api/v1/chat-threads", headers={"X-Request-ID": "trace-from-gateway"}
    )
    assert echoed.headers["X-Request-ID"] == "trace-from-gateway"


@pytest.mark.asyncio
async def test_request_id_skips_unprintable_values(client: AsyncClient) -> None:
    response = await client.get("/api/v1/chat-threads", headers={"X-Request-ID": "a" * 200})

    assert response.headers["X-Request-ID"] != "a" * 200