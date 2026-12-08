from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from infra.database import get_session
from modules.feedback.schemas import (
    FeedbackCreate,
    FeedbackDelete,
    FeedbackResponse,
    FeedbackStatsResponse,
    FeedbackSummary,
)
from modules.feedback.service import FeedbackService
from modules.user.dependencies import CurrentUserId

router = APIRouter(prefix="/feedback", tags=["回答反馈"])


def get_service(
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> FeedbackService:
    return FeedbackService(session, request.app.state.agent)


@router.post("", response_model=FeedbackResponse, status_code=status.HTTP_200_OK)
async def submit_feedback(
    body: FeedbackCreate,
    user_id: CurrentUserId,
    service: Annotated[FeedbackService, Depends(get_service)],
) -> FeedbackResponse:
    """提交或改评。同一回答只有一票，重复提交覆盖原评价。"""
    feedback = await service.submit(user_id, body)
    return FeedbackResponse.model_validate(feedback)


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
async def delete_feedback(
    body: FeedbackDelete,
    user_id: CurrentUserId,
    service: Annotated[FeedbackService, Depends(get_service)],
) -> Response:
    await service.delete(user_id, body)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/threads/{thread_id}", response_model=list[FeedbackSummary])
async def list_thread_feedback(
    thread_id: UUID,
    user_id: CurrentUserId,
    service: Annotated[FeedbackService, Depends(get_service)],
) -> list[FeedbackSummary]:
    """当前用户在某会话里的全部评价，前端用于刷新后恢复已评状态。"""
    items = await service.list_for_thread(user_id, thread_id)
    return [FeedbackSummary(message_id=item.message_id, rating=item.rating) for item in items]


@router.get("/stats", response_model=FeedbackStatsResponse)
async def feedback_stats(
    user_id: CurrentUserId,
    service: Annotated[FeedbackService, Depends(get_service)],
    days: Annotated[int | None, Query(ge=1, le=365)] = None,
) -> FeedbackStatsResponse:
    stats = await service.stats(user_id, days)
    return FeedbackStatsResponse(**stats)
