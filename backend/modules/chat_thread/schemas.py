from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from common.schema import BaseSchema


class ChatThreadCreate(BaseSchema):
    title: str = Field(default="新会话", min_length=1, max_length=200)

    @field_validator("title", mode="before")
    @classmethod
    def normalize_title(cls, value: str) -> str:
        return value.strip()


class ChatThreadResponse(BaseSchema):
    id: UUID
    title: str
    created_at: datetime
    updated_at: datetime


class ChatMessageResponse(BaseModel):
    role: Literal["user", "assistant"]
    content: str
    id: str | None = None
    additional_info: Any | None = None


class ChatHistoryResponse(BaseModel):
    thread_id: UUID
    messages: list[ChatMessageResponse]
    interrupt: dict[str, Any] | None = None
    additional_info: Any | None = None
