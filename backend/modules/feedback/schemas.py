from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from common.schema import BaseSchema

RATINGS = ("up", "down")
MAX_REASON_LENGTH = 500


class FeedbackCreate(BaseModel):
    """提交或改评。

    - 同一 (user, thread, message) 只有一票，重复提交覆盖原评价（改评）；
    - message_id 必填：前端只对能拿到 ID 的 AI 消息开放反馈入口。
    """

    thread_id: UUID
    message_id: str = Field(min_length=1, max_length=64)
    rating: str = Field(description="评价：up 点赞 / down 点踩")
    reason: str | None = Field(default=None, max_length=MAX_REASON_LENGTH)


class FeedbackDelete(BaseModel):
    thread_id: UUID
    message_id: str = Field(min_length=1, max_length=64)


class FeedbackResponse(BaseSchema):
    id: UUID
    thread_id: UUID
    message_id: str
    rating: str
    reason: str | None = None
    created_at: datetime


class FeedbackSummary(BaseSchema):
    message_id: str
    rating: str


class FeedbackStatsResponse(BaseModel):
    up: int
    down: int
    reasons: list[str]
