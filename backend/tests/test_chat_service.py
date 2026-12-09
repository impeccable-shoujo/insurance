from types import SimpleNamespace
from uuid import uuid4

import pytest
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.types import Command

from modules.chat.schemas import ChatRequest
from modules.chat.service import STREAM_ERROR_MESSAGE, ChatService
from modules.chat_thread.exceptions import ChatThreadNotFoundError

DONE_NULL = '{"message_id": null}'


def done_event(message_id: str | None = None) -> tuple[str, str]:
    return ("done", f'{{"message_id": "{message_id}"}}' if message_id else DONE_NULL)


class FakeRepository:
    def __init__(self, owned: bool = True) -> None:
        self.owned = owned
        self.checked: list[tuple] = []

    async def find_owned(self, thread_id, user_id):
        self.checked.append((thread_id, user_id))
        return object() if self.owned else None


class FakeStream:
    def __init__(self, events: list[dict], interrupts: list | None = None) -> None:
        self.events = events
        self._interrupts = interrupts or []

    def __aiter__(self):
        async def generator():
            for event in self.events:
                yield event

        return generator()

    async def interrupts(self):
        return self._interrupts


class FakeAgent:
    def __init__(self, events: list[dict], interrupts: list | None = None) -> None:
        self.stream = FakeStream(events, interrupts)
        self.inputs = []
        self.updated_states = []
        self.state_messages: list = []

    async def astream_events(self, agent_input, config, version, context, transformers):
        self.inputs.append((agent_input, config, context))
        return self.stream

    async def aupdate_state(self, config, values):
        self.updated_states.append((config, values))

    async def aget_state(self, config):
        return SimpleNamespace(values={"messages": self.state_messages})


class ExplodingStream(FakeStream):
    def __init__(self) -> None:
        super().__init__([])

    def __aiter__(self):
        async def generator():
            yield {"method": "messages", "params": {"namespace": "", "data": [AIMessage(content="半截")]}}
            raise RuntimeError("model exploded")

        return generator()


class ExplodingAgent(FakeAgent):
    def __init__(self) -> None:
        super().__init__([])
        self.stream = ExplodingStream()


def make_service(agent: FakeAgent, owned: bool = True) -> tuple[ChatService, FakeRepository]:
    repository = FakeRepository(owned)
    service = ChatService.__new__(ChatService)
    service.repository = repository
    service.agent = agent
    return service, repository


class FakeSession:
    def __init__(self, store: list) -> None:
        self.store = store

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return None

    def add(self, obj):
        self.store.append(obj)

    async def commit(self):
        return None


class FakeSessionFactory:
    def __init__(self) -> None:
        self.store: list = []

    def __call__(self):
        return FakeSession(self.store)


def ai_event(message: AIMessage, namespace: str = "agent") -> dict:
    return {"method": "messages", "params": {"namespace": namespace, "data": [message]}}


def custom_event(data: dict) -> dict:
    return {"method": "custom", "params": {"data": data}}


@pytest.mark.asyncio
async def test_compliance_warning_emitted_and_logged(monkeypatch) -> None:
    """回答含红线词时发 compliance_warning 事件并写留痕表。"""
    import modules.chat.service as chat_service_module

    factory = FakeSessionFactory()
    monkeypatch.setattr(chat_service_module, "AsyncSessionFactory", factory)

    thread_id = uuid4()
    agent = FakeAgent([ai_event(AIMessage(content="这个产品稳赚不赔，放心买。", id="msg-9"))])
    service, _ = make_service(agent)

    events = [
        event
        async for event in service.stream_chat(7, ChatRequest(thread_id=thread_id, message="稳吗"))
    ]

    assert [(e.event, e.data) for e in events] == [
        ("message", "这个产品稳赚不赔，放心买。"),
        ("compliance_warning", '{"rules": ["承诺收益"]}'),
        done_event(),
    ]
    assert len(factory.store) == 1
    event_row = factory.store[0]
    assert event_row.user_id == 7
    assert event_row.thread_id == thread_id
    assert event_row.matched_rules == ["承诺收益"]
    assert event_row.answer_snippet == "这个产品稳赚不赔，放心买。"


@pytest.mark.asyncio
async def test_compliance_log_failure_does_not_break_stream(monkeypatch) -> None:
    """留痕写库失败只记日志，回答正常收尾。"""
    import modules.chat.service as chat_service_module

    class BrokenFactory:
        def __call__(self):
            raise RuntimeError("db down")

    monkeypatch.setattr(chat_service_module, "AsyncSessionFactory", BrokenFactory())

    agent = FakeAgent([ai_event(AIMessage(content="稳赚不赔", id="msg-9"))])
    service, _ = make_service(agent)

    events = [
        event
        async for event in service.stream_chat(7, ChatRequest(thread_id=uuid4(), message="稳吗"))
    ]

    assert [e.event for e in events] == ["message", "compliance_warning", "done"]


@pytest.mark.asyncio
async def test_safe_answer_has_no_compliance_event(monkeypatch) -> None:
    import modules.chat.service as chat_service_module

    factory = FakeSessionFactory()
    monkeypatch.setattr(chat_service_module, "AsyncSessionFactory", factory)

    agent = FakeAgent([ai_event(AIMessage(content="等待期 180 天，以条款为准。", id="msg-1"))])
    service, _ = make_service(agent)

    events = [
        event
        async for event in service.stream_chat(7, ChatRequest(thread_id=uuid4(), message="等待期"))
    ]

    assert "compliance_warning" not in [e.event for e in events]
    assert factory.store == []


@pytest.mark.asyncio
async def test_non_owned_thread_rejected() -> None:
    agent = FakeAgent([])
    service, repository = make_service(agent, owned=False)
    request = ChatRequest(thread_id=uuid4(), message="你好")

    with pytest.raises(ChatThreadNotFoundError):
        await anext(service.stream_chat(7, request))

    assert repository.checked == [(request.thread_id, 7)]
    assert agent.inputs == []


@pytest.mark.asyncio
async def test_new_message_uses_human_message_input() -> None:
    thread_id = uuid4()
    agent = FakeAgent([])
    service, _ = make_service(agent)

    events = [event async for event in service.stream_chat(7, ChatRequest(thread_id=thread_id, message="你好"))]

    agent_input, config, context = agent.inputs[0]
    assert isinstance(agent_input["messages"][0], HumanMessage)
    assert agent_input["messages"][0].content == "你好"
    assert config["configurable"]["thread_id"] == str(thread_id)
    assert context.user_id == 7
    assert [(e.event, e.data) for e in events] == [done_event()]


@pytest.mark.asyncio
async def test_decision_resumes_interrupt() -> None:
    agent = FakeAgent([])
    service, _ = make_service(agent)
    request = ChatRequest(thread_id=uuid4(), decision={"action": "approve"})

    await anext(service.stream_chat(7, request))

    agent_input = agent.inputs[0][0]
    assert isinstance(agent_input, Command)
    assert agent_input.resume == {"action": "approve"}


@pytest.mark.asyncio
async def test_ai_message_and_additional_info_are_streamed() -> None:
    references = {"ref-001": {"clause_name": "test.pdf"}}
    agent = FakeAgent(
        [
            ai_event({"event": "message-start", "id": "msg-1"}),
            ai_event(AIMessage(content="等待期 180 天", id="msg-1")),
            custom_event({"type": "additional_info", "data": references}),
        ]
    )
    service, _ = make_service(agent)

    events = [
        event
        async for event in service.stream_chat(
            7, ChatRequest(thread_id=uuid4(), message="等待期")
        )
    ]

    assert [(e.event, e.data) for e in events] == [
        ("message", "等待期 180 天"),
        ("additional_info", references),
        done_event("msg-1"),
    ]
    assert agent.updated_states[0][1] == {"additional_info": {"msg-1": references}}


@pytest.mark.asyncio
async def test_dict_delta_with_namespace_is_streamed() -> None:
    agent = FakeAgent(
        [
            ai_event({"delta": {"text": "片段"}}, namespace="chain"),
            ai_event({"event": "message-start", "id": "msg-9"}),
        ]
    )
    service, _ = make_service(agent)

    events = [
        event
        async for event in service.stream_chat(
            7, ChatRequest(thread_id=uuid4(), message="继续")
        )
    ]

    assert [(e.event, e.data) for e in events] == [("message", "片段"), done_event("msg-9")]
    assert agent.updated_states == []


@pytest.mark.asyncio
async def test_interrupt_prevents_state_update() -> None:
    pending = {"plan": {"items": []}, "confirm_info": "是否保存？"}
    agent = FakeAgent(
        [
            ai_event(AIMessage(content="方案如下", id="msg-2")),
            custom_event({"type": "additional_info", "data": {"ref-001": {}}}),
        ],
        interrupts=[type("Interrupt", (), {"value": pending})()],
    )
    service, _ = make_service(agent)

    events = [
        event
        async for event in service.stream_chat(
            7, ChatRequest(thread_id=uuid4(), message="推荐方案")
        )
    ]

    assert ("interrupt", pending) in [(e.event, e.data) for e in events]
    assert events[-1].event == "done"
    assert agent.updated_states == []


@pytest.mark.asyncio
async def test_reference_attaches_to_last_state_message() -> None:
    """引用按状态里最后一条 AI 消息落库，而不是流里的 message-start 事件（P1-4）。"""
    references = {"ref-001": {"clause_name": "test.pdf"}}
    agent = FakeAgent(
        [
            ai_event({"event": "message-start", "id": "nested-msg"}, namespace="agent:sub"),
            ai_event(AIMessage(content="答案", id="outer-msg")),
            custom_event({"type": "additional_info", "data": references}),
        ]
    )
    agent.state_messages = [HumanMessage(content="问"), AIMessage(content="答案", id="outer-msg")]
    service, _ = make_service(agent)

    [event async for event in service.stream_chat(7, ChatRequest(thread_id=uuid4(), message="等待期"))]

    assert agent.updated_states[0][1] == {"additional_info": {"outer-msg": references}}


@pytest.mark.asyncio
async def test_reference_falls_back_to_stream_message_id_without_state() -> None:
    references = {"ref-001": {"clause_name": "test.pdf"}}
    agent = FakeAgent(
        [
            ai_event({"event": "message-start", "id": "msg-stream"}),
            ai_event(AIMessage(content="答案", id="msg-stream")),
            custom_event({"type": "additional_info", "data": references}),
        ]
    )
    service, _ = make_service(agent)

    [event async for event in service.stream_chat(7, ChatRequest(thread_id=uuid4(), message="等待期"))]

    assert agent.updated_states[0][1] == {"additional_info": {"msg-stream": references}}


@pytest.mark.asyncio
async def test_multiple_reference_events_are_merged() -> None:
    first = {"ref-001": {"clause_name": "a.pdf"}}
    second = {"ref-002": {"clause_name": "b.pdf"}}
    agent = FakeAgent(
        [
            ai_event({"event": "message-start", "id": "msg-1"}),
            ai_event(AIMessage(content="答案", id="msg-1")),
            custom_event({"type": "additional_info", "data": first}),
            custom_event({"type": "additional_info", "data": second}),
        ]
    )
    service, _ = make_service(agent)

    events = [
        event
        async for event in service.stream_chat(
            7, ChatRequest(thread_id=uuid4(), message="对比两个产品")
        )
    ]

    updates = [e.data for e in events if e.event == "additional_info"]
    assert updates[-1] == {**first, **second}
    assert agent.updated_states[0][1] == {
        "additional_info": {"msg-1": {**first, **second}}
    }


@pytest.mark.asyncio
async def test_stream_failure_emits_error_event_then_done() -> None:
    agent = ExplodingAgent()
    service, _ = make_service(agent)

    events = [
        event
        async for event in service.stream_chat(
            7, ChatRequest(thread_id=uuid4(), message="你好")
        )
    ]

    assert [(e.event, e.data) for e in events] == [
        ("message", "半截"),
        ("error", STREAM_ERROR_MESSAGE),
        done_event(),
    ]
    assert agent.updated_states == []
