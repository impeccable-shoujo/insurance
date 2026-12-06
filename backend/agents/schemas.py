from dataclasses import dataclass
from typing import Annotated, Any, Literal

from langgraph.graph import MessagesState
from pydantic import BaseModel, Field

Intent = Literal[
    "chitchat",
    "recommendation_plan",
    "claim",
    "human_handoff",
    "fallback",
]


@dataclass(frozen=True)
class InsuranceAgentContext:
    user_id: int


class RouteResult(BaseModel):
    """意图识别结果"""

    intent: Intent = Field(description="本轮消息应该进入的工作流")
    reason: str = Field(description="判断该意图的理由")


AdditionalInfo = dict[str, Any]


def merge_additional_info(
    left: dict[str, AdditionalInfo],
    right: dict[str, AdditionalInfo],
) -> dict[str, AdditionalInfo]:
    """按 AI 消息 id 合并引用信息"""
    if not left:
        return right
    if not right:
        return left
    return {**left, **right}


class InsuranceAgentState(MessagesState):
    """保险顾问主 Graph 状态"""

    previous_workflow: Intent
    active_workflow: Intent
    additional_info: Annotated[dict[str, AdditionalInfo], merge_additional_info]
