from types import SimpleNamespace
from uuid import uuid4

import pytest
from langchain_core.messages import AIMessage, HumanMessage

from modules.chat_thread.exceptions import ChatThreadNotFoundError
from modules.chat_thread.service import ChatThreadService


class FakeRepository:
    def __init__(self, owned: bool = True) -> None:
        self.owned = owned

    async def find_owned(self, thread_id, user_id):
        return object() if self.owned else None


class FakeSession:
    def __init__(self) -> None:
        self.committed = 0

    async def flush(self):
        return None

    async def refresh(self, instance):
        return None

    async def commit(self):
        self.committed += 1


class FakeAgent:
    def __init__(self, snapshot) -> None:
        self.snapshot = snapshot
        self.deleted: list[str] = []
        self.checkpointer = SimpleNamespace(adelete_thread=self.delete_thread)

    async def aget_state(self, config):
        return self.snapshot

    async def delete_thread(self, thread_id):
        self.deleted.append(thread_id)


def make_service(owned: bool, snapshot=None) -> tuple[ChatThreadService, FakeSession, FakeAgent]:
    session = FakeSession()
    agent = FakeAgent(snapshot)
    service = ChatThreadService.__new__(ChatThreadService)
    service.session = session
    service.agent = agent
    service.repository = FakeRepository(owned)
    return service, session, agent


@pytest.mark.asyncio
async def test_history_requires_ownership() -> None:
    service, _, _ = make_service(owned=False)

    with pytest.raises(ChatThreadNotFoundError):
        await service.get_history(uuid4(), 2)


@pytest.mark.asyncio
async def test_history_maps_roles_and_attaches_references() -> None:
    user_msg = HumanMessage(content="这个问题", id="u1")
    assistant_msg = AIMessage(content="这是回答", id="a1")
    references = {"ref-001": {"clause_name": "test.pdf"}}
    snapshot = SimpleNamespace(
        values={"messages": [user_msg, assistant_msg], "additional_info": {"a1": references}},
        interrupts=[],
        tasks=[],
    )
    service, _, _ = make_service(owned=True, snapshot=snapshot)

    result = await service.get_history(uuid4(), 1)

    assert [(m.role, m.content) for m in result.messages] == [
        ("user", "这个问题"),
        ("assistant", "这是回答"),
    ]
    assert result.messages[1].additional_info == references
    assert result.messages[0].additional_info is None


@pytest.mark.asyncio
async def test_delete_rejects_foreign_thread_without_deleting_checkpoint() -> None:
    service, session, agent = make_service(owned=False)

    with pytest.raises(ChatThreadNotFoundError):
        await service.delete(uuid4(), 2)

    assert agent.deleted == []
    assert session.committed == 0
