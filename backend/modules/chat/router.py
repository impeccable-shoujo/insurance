from collections.abc import AsyncIterator, Callable

from fastapi import APIRouter, Depends, Request
from fastapi.sse import EventSourceResponse, ServerSentEvent
from sqlalchemy.ext.asyncio import AsyncSession

from core.config import settings
from core.rate_limit import quota_limiter
from infra.database import get_session
from modules.chat.schemas import ChatRequest
from modules.chat.service import ChatService
from modules.user.dependencies import CurrentUserId

router = APIRouter(prefix="/chat", tags=["对话接口"])


async def enforce_chat_quota(user_id: int) -> None:
    """对话按用户限流：每次请求都会触发 LLM + 向量检索，直接对应 API 成本。"""
    await quota_limiter.hit(
        f"chat:minute:{user_id}",
        limit=settings.chat_requests_per_minute,
        window_seconds=60,
    )
    await quota_limiter.hit(
        f"chat:day:{user_id}",
        limit=settings.chat_requests_per_day,
        window_seconds=86400,
    )


async def get_chat_stream(
    request: Request,
    body: ChatRequest,
    user_id: CurrentUserId,
    session: AsyncSession = Depends(get_session),
) -> Callable[[], AsyncIterator[ServerSentEvent]]:
    await enforce_chat_quota(user_id)
    service = ChatService(session, request.app.state.agent)
    await service.validate_thread(user_id, body.thread_id)
    return lambda: service.stream_chat(user_id, body)


@router.post("", response_class=EventSourceResponse)
async def chat(
    body: ChatRequest,
    user_id: CurrentUserId,
    stream_factory: Callable[[], AsyncIterator[ServerSentEvent]] = Depends(get_chat_stream),
):
    async for event in stream_factory():
        yield event
