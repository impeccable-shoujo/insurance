from uuid import uuid4

import pytest
from pydantic import ValidationError

from modules.chat.schemas import MAX_MESSAGE_LENGTH, ChatRequest


def test_accepts_message_only() -> None:
    request = ChatRequest(thread_id=uuid4(), message="30岁想买医疗险")

    assert request.message == "30岁想买医疗险"
    assert request.decision is None


def test_accepts_decision_only() -> None:
    request = ChatRequest(thread_id=uuid4(), decision={"action": "approve"})

    assert request.decision == {"action": "approve"}


def test_accepts_reject_with_reason() -> None:
    request = ChatRequest(
        thread_id=uuid4(),
        decision={"action": "reject", "reject_reason": "预算太高"},
    )

    assert request.decision is not None
    assert request.decision["reject_reason"] == "预算太高"


def test_rejects_empty_payload() -> None:
    """既没有 message 也没有 decision 时不应触达模型（P1-2）。"""
    with pytest.raises(ValidationError):
        ChatRequest(thread_id=uuid4())


def test_rejects_both_message_and_decision() -> None:
    with pytest.raises(ValidationError):
        ChatRequest(thread_id=uuid4(), message="你好", decision={"action": "approve"})


@pytest.mark.parametrize("message", ["", "   ", "\n", " \t ", "\n\n", " \r\n "])
def test_rejects_blank_message(message: str) -> None:
    with pytest.raises(ValidationError):
        ChatRequest(thread_id=uuid4(), message=message)


def test_rejects_overlong_message() -> None:
    with pytest.raises(ValidationError):
        ChatRequest(thread_id=uuid4(), message="x" * (MAX_MESSAGE_LENGTH + 1))


def test_accepts_message_at_limit() -> None:
    request = ChatRequest(thread_id=uuid4(), message="x" * MAX_MESSAGE_LENGTH)

    assert len(request.message or "") == MAX_MESSAGE_LENGTH


@pytest.mark.parametrize(
    "decision",
    [
        {},
        {"action": "maybe"},
        {"action": "approve", "unexpected": 1},
        {"action": "reject", "reject_reason": 123},
        {"action": "reject", "reject_reason": "x" * 501},
    ],
)
def test_rejects_malformed_decision(decision: dict) -> None:
    with pytest.raises(ValidationError):
        ChatRequest(thread_id=uuid4(), decision=decision)