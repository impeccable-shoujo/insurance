import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from agents.intent_router import RouteResult
from agents.orchestrator import find_previous_ai_message, route_node


class FakeRouter:
    def __init__(self, result) -> None:
        self.result = result
        self.calls = []

    async def route(self, message, context):
        self.calls.append((message, context))
        return self.result


@pytest.fixture
def patch_router(monkeypatch):
    def apply(result):
        router = FakeRouter(result)
        monkeypatch.setattr("agents.orchestrator.get_intent_router", lambda: router)
        return router

    return apply


def test_find_previous_ai_message_skips_tool_calls_and_empty() -> None:
    messages = [
        HumanMessage(content="问题"),
        AIMessage(content=""),
        AIMessage(content="", tool_calls=[{"name": "tool", "args": {}, "id": "1"}]),
        ToolMessage(content="结果", tool_call_id="1"),
        AIMessage(content="上一条可见回复"),
        AIMessage(content="当前回复"),
    ]

    assert find_previous_ai_message(messages) == "上一条可见回复"


@pytest.mark.asyncio
async def test_social_reply_goes_to_end(patch_router) -> None:
    router = patch_router("您好，我是您的保险顾问")

    command = await route_node(
        {
            "messages": [HumanMessage(content="你好")],
            "active_workflow": "recommendation_plan",
        }
    )

    assert command.goto == "__end__"
    assert command.update["active_workflow"] == "chitchat"
    assert command.update["messages"][0].content == "您好，我是您的保险顾问"
    assert "recommendation_plan" in router.calls[0][1]


@pytest.mark.asyncio
async def test_model_result_routes_to_workflow(patch_router) -> None:
    router = patch_router(RouteResult(intent="claim", reason="用户询问理赔材料"))

    command = await route_node(
        {
            "messages": [HumanMessage(content="理赔需要什么材料")],
            "active_workflow": "chitchat",
        }
    )

    assert command.goto == "claim"
    assert command.update["active_workflow"] == "claim"
    assert command.update["previous_workflow"] == "chitchat"
    assert router.calls[0][0] == "理赔需要什么材料"
