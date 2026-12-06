import pytest

from agents.intent_router import (
    IntentRouter,
    match_social_intent,
    normalize_message,
    response_by_social_intent,
)
from agents.schemas import RouteResult


class FakeStructuredModel:
    def __init__(self, result: RouteResult | None = None, fail: bool = False) -> None:
        self.result = result
        self.fail = fail
        self.messages = None

    async def ainvoke(self, messages):
        self.messages = messages
        if self.fail:
            raise RuntimeError("model unavailable")
        return self.result


def make_router(model: FakeStructuredModel) -> IntentRouter:
    router = IntentRouter.__new__(IntentRouter)
    router.model = model
    return router


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        ("你好", "greeting"),
        ("您好呀", "greeting"),
        ("Hello", "greeting"),
        ("在吗", "greeting"),
        ("谢谢你", "thanks"),
        ("多谢！", "thanks"),
        ("辛苦了", "thanks"),
        ("再见", "goodbye"),
        ("没事了", "goodbye"),
    ],
)
def test_social_intent_matches(message: str, expected: str) -> None:
    assert match_social_intent(message) == expected


def test_social_intent_ignores_business_message() -> None:
    assert match_social_intent("我想咨询百万医疗险的等待期") is None
    assert match_social_intent("你好，我的理赔进度怎么样") is None


def test_normalize_message_strips_punctuation() -> None:
    assert normalize_message("你好，世界！") == "你好世界"
    assert normalize_message("HE LLO~") == "hello"


def test_social_response_is_non_empty() -> None:
    for intent in ("greeting", "thanks", "goodbye"):
        assert response_by_social_intent(intent)


@pytest.mark.asyncio
async def test_social_message_short_circuits_model() -> None:
    model = FakeStructuredModel()
    router = make_router(model)

    result = await router.route("你好", "")

    assert isinstance(result, str)
    assert model.messages is None


@pytest.mark.asyncio
async def test_model_result_returned() -> None:
    expected = RouteResult(intent="claim", reason="用户询问理赔流程")
    model = FakeStructuredModel(result=expected)
    router = make_router(model)

    result = await router.route("如何申请理赔？", "上轮对话")

    assert result == expected
    assert "如何申请理赔？" in model.messages[1].content


@pytest.mark.asyncio
async def test_model_failure_falls_back() -> None:
    router = make_router(FakeStructuredModel(fail=True))

    result = await router.route("推荐一份保险方案", "")

    assert isinstance(result, RouteResult)
    assert result.intent == "fallback"
    assert result.reason == "模型意图识别失败"
