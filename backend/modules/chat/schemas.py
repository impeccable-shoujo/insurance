from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator

MAX_MESSAGE_LENGTH = 4000
DECISION_ACTIONS = ("approve", "reject")


class ChatRequest(BaseModel):
    """基础对话请求。

    - 新消息走 `message`，恢复 interrupt 走 `decision`，二者必须且只能提供一个；
    - `message` 有长度上限，避免单次请求把 token 成本放大到不可控；
    - `decision` 只接受 `{action, reject_reason?}`，拒绝把任意结构透传给工具。
    """

    thread_id: UUID
    message: str | None = Field(default=None, min_length=1, max_length=MAX_MESSAGE_LENGTH)
    decision: dict[str, Any] | None = None

    @field_validator("message")
    @classmethod
    def reject_blank_message(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("message 不能是纯空白字符串")
        return value

    @model_validator(mode="after")
    def validate_single_input(self) -> "ChatRequest":
        if (self.message is None) == (self.decision is None):
            raise ValueError("message 与 decision 必须且只能提供一个")

        if self.decision is not None:
            action = self.decision.get("action")
            if action not in DECISION_ACTIONS:
                raise ValueError("decision.action 只能是 approve 或 reject")
            extra = set(self.decision) - {"action", "reject_reason"}
            if extra:
                raise ValueError(f"decision 包含未知字段：{sorted(extra)}")
            reason = self.decision.get("reject_reason")
            if reason is not None and not isinstance(reason, str):
                raise ValueError("decision.reject_reason 必须是字符串")
            if isinstance(reason, str) and len(reason) > 500:
                raise ValueError("decision.reject_reason 长度不能超过 500")
        return self


__all__ = ["ChatRequest", "MAX_MESSAGE_LENGTH", "DECISION_ACTIONS"]