from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from infra.database import get_session
from modules.user.dependencies import CurrentUserId
from modules.chat_thread.schemas import (
    ChatHistoryResponse,
    ChatThreadCreate,
    ChatThreadResponse,
)
from modules.chat_thread.service import ChatThreadService

router = APIRouter(prefix="/chat-threads", tags=["会话管理"])


def get_service(
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> ChatThreadService:
    return ChatThreadService(session, request.app.state.agent)


@router.post("", response_model=ChatThreadResponse)
async def create_chat_thread(
    request: ChatThreadCreate,
    user_id: CurrentUserId,
    service: ChatThreadService = Depends(get_service),
) -> ChatThreadResponse:
    return await service.add(user_id, request.title)


@router.get("", response_model=list[ChatThreadResponse])
async def list_chat_threads(
    user_id: CurrentUserId,
    service: ChatThreadService = Depends(get_service),
) -> list[ChatThreadResponse]:
    return await service.list_by_user(user_id)


@router.get("/{thread_id}/messages", response_model=ChatHistoryResponse)
async def get_chat_history(
    thread_id: UUID,
    user_id: CurrentUserId,
    service: ChatThreadService = Depends(get_service),
) -> ChatHistoryResponse:
    return await service.get_history(thread_id, user_id)


@router.patch("/{thread_id}", response_model=ChatThreadResponse)
async def rename_chat_thread(
    thread_id: UUID,
    request: ChatThreadCreate,
    user_id: CurrentUserId,
    service: ChatThreadService = Depends(get_service),
) -> ChatThreadResponse:
    return await service.rename(thread_id, user_id, request.title)


@router.delete("/{thread_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_chat_thread(
    thread_id: UUID,
    user_id: CurrentUserId,
    service: ChatThreadService = Depends(get_service),
) -> Response:
    await service.delete(thread_id, user_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
