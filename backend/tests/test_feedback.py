from types import SimpleNamespace
from uuid import uuid4

import pytest
from langchain_core.messages import AIMessage, HumanMessage

from core.exceptions import BadRequestError
from modules.chat_thread.exceptions import ChatThreadNotFoundError
from modules.feedback.exceptions import FeedbackMessageNotFoundError
from modules.feedback.schemas import FeedbackCreate, FeedbackDelete
from modules.feedback.service import FeedbackService


async def noop(*args, **kwargs):
    return None


class FakeRepository:
    def __init__(self) -> None:
        self.rows: dict[tuple, SimpleNamespace] = {}
        self.deleted: list[tuple] = []
        self.stats_result = {"up": 3, "down": 1, "reasons": ["太保守"]}

    async def find_by_message(self, user_id, thread_id, message_id):
        return self.rows.get((user_id, thread_id, message_id))

    async def list_by_thread(self, user_id, thread_id):
        return [
            row for (uid, tid, _), row in self.rows.items() if uid == user_id and tid == thread_id
        ]

    async def stats(self, user_id, days):
        self.stats_days = days
        return self.stats_result

    def add(self, feedback) -> None:
        self.rows[(feedback.user_id, feedback.thread_id, feedback.message_id)] = feedback

    async def delete_by_message(self, user_id, thread_id, message_id) -> None:
        self.deleted.append((user_id, thread_id, message_id))
        self.rows.pop((user_id, thread_id, message_id), None)


class FakeAgent:
    def __init__(self, messages) -> None:
        self.messages = messages

    async def aget_state(self, config):
        return SimpleNamespace(values={"messages": self.messages})


def make_service(agent=None, owned=True):
    service = FeedbackService(SimpleNamespace(), agent or FakeAgent([]))
    service.session.commit = noop
    service.session.refresh = noop

    async def find_owned(thread_id, user_id):
        return object() if owned else None

    service.threads.find_owned = find_owned
    repository = FakeRepository()
    service.repository = repository
    return service, repository


def make_feedback(thread_id, message_id, rating="up"):
    return SimpleNamespace(
        id=uuid4(),
        thread_id=thread_id,
        message_id=message_id,
        rating=rating,
        reason=None,
        created_at=None,
    )


@pytest.mark.asyncio
async def test_submit_creates_feedback_with_snippet():
    thread_id = uuid4()
    answer = AIMessage(content="等待期 180 天，以条款为准。", id="msg-1")
    agent = FakeAgent([HumanMessage(content="等待期多久"), answer])
    service, repository = make_service(agent)

    feedback = await service.submit(
        7, FeedbackCreate(thread_id=thread_id, message_id="msg-1", rating="down", reason="太保守")
    )

    assert feedback.user_id == 7
    assert feedback.thread_id == thread_id
    assert feedback.message_id == "msg-1"
    assert feedback.rating == "down"
    assert feedback.reason == "太保守"
    assert feedback.message_snippet == "等待期 180 天，以条款为准。"
    assert (7, thread_id, "msg-1") in repository.rows


@pytest.mark.asyncio
async def test_submit_resnippet_truncated_to_500_chars():
    thread_id = uuid4()
    agent = FakeAgent([AIMessage(content="长" * 600, id="msg-1")])
    service, _ = make_service(agent)

    feedback = await service.submit(
        7, FeedbackCreate(thread_id=thread_id, message_id="msg-1", rating="up")
    )

    assert feedback.message_snippet == "长" * 500


@pytest.mark.asyncio
async def test_resubmit_updates_existing_vote():
    thread_id = uuid4()
    service, repository = make_service()
    repository.rows[(7, thread_id, "msg-1")] = make_feedback(thread_id, "msg-1", rating="up")

    feedback = await service.submit(
        7, FeedbackCreate(thread_id=thread_id, message_id="msg-1", rating="down", reason="理由")
    )

    assert feedback.rating == "down"
    assert feedback.reason == "理由"
    assert len(repository.rows) == 1


@pytest.mark.asyncio
async def test_invalid_rating_rejected():
    service, _ = make_service()
    with pytest.raises(BadRequestError):
        await service.submit(
            7, FeedbackCreate(thread_id=uuid4(), message_id="msg-1", rating="meh")
        )


@pytest.mark.asyncio
async def test_thread_not_owned_rejected():
    service, _ = make_service(owned=False)
    with pytest.raises(ChatThreadNotFoundError):
        await service.submit(7, FeedbackCreate(thread_id=uuid4(), message_id="msg-1", rating="up"))


@pytest.mark.asyncio
async def test_unknown_message_rejected():
    service, _ = make_service(FakeAgent([AIMessage(content="答案", id="msg-1")]))
    with pytest.raises(FeedbackMessageNotFoundError):
        await service.submit(
            7, FeedbackCreate(thread_id=uuid4(), message_id="msg-999", rating="up")
        )


@pytest.mark.asyncio
async def test_delete_is_idempotent():
    thread_id = uuid4()
    service, repository = make_service()
    data = FeedbackDelete(thread_id=thread_id, message_id="msg-1")

    await service.delete(7, data)
    await service.delete(7, data)

    assert repository.deleted == [(7, thread_id, "msg-1"), (7, thread_id, "msg-1")]


@pytest.mark.asyncio
async def test_stats_rejects_out_of_range_days():
    service, _ = make_service()
    with pytest.raises(BadRequestError):
        await service.stats(7, 0)
    with pytest.raises(BadRequestError):
        await service.stats(7, 366)


@pytest.mark.asyncio
async def test_stats_passes_window_to_repository():
    service, repository = make_service()

    result = await service.stats(7, 14)

    assert repository.stats_days == 14
    assert result == {"up": 3, "down": 1, "reasons": ["太保守"]}
