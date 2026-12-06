from collections.abc import AsyncIterator, Callable
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.sse import EventSourceResponse, ServerSentEvent
from sqlalchemy.ext.asyncio import AsyncSession

from infra.database import get_session
from modules.chat.schemas import ChatRequest
from modules.chat.service import ChatService
from modules.user.dependencies import CurrentUserId

router = APIRouter(prefix="/chat", tags=["对话接口"])


async def get_chat_stream(
    request: Request,
    body: ChatRequest,
    user_id: CurrentUserId,
    session: AsyncSession = Depends(get_session),
) -> Callable[[], AsyncIterator[ServerSentEvent]]:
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
