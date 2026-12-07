from functools import lru_cache

from langchain_core.language_models import BaseChatModel
from langchain_openai import ChatOpenAI

from core.config import settings
from core.llm_logging import llm_call_logger


def create_chat_model(
    *,
    model: str | None = None,
    temperature: float = 0.3,
    max_tokens: int = 2048,
    **kwargs,
) -> BaseChatModel:
    return ChatOpenAI(
        model=model or settings.dashscope_model,
        api_key=settings.dashscope_api_key,
        base_url=settings.dashscope_base_url,
        temperature=temperature,
        max_tokens=max_tokens,
        max_retries=2,
        timeout=settings.llm_timeout_seconds,
        callbacks=[llm_call_logger],
        **kwargs,
    )


@lru_cache(maxsize=1)
def get_chat_model() -> BaseChatModel:
    return create_chat_model()


def call_vision(prompt: str, image_urls: list[str]) -> str:
    import dashscope

    dashscope.base_http_api_url = settings.dashscope_native_base_url
    response = dashscope.MultiModalConversation.call(
        api_key=settings.dashscope_api_key,
        model=settings.dashscope_model,
        messages=[
            {
                "role": "user",
                "content": [{"image": url} for url in image_urls] + [{"text": prompt}],
            }
        ],
    )
    if response.status_code != 200:
        raise RuntimeError(f"百炼多模态调用失败：{response.code} {response.message}")
    return response.output.choices[0].message.content[0]["text"]
