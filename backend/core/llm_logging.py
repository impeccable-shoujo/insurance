"""LLM 调用的结构化日志：耗时、token 用量、模型名。

用同步版 `BaseCallbackHandler`，这样同步的 `invoke`（RAG 入库）与异步的
`ainvoke`（对话）都能复用同一个 handler。
"""

import time
import uuid
from typing import Any

from langchain_core.callbacks import BaseCallbackHandler

from core.logging import get_logger

logger = get_logger(__name__)


def _token_usage(response: Any) -> tuple[int | None, int | None]:
    llm_output = getattr(response, "llm_output", None) or {}
    usage = llm_output.get("token_usage") or llm_output.get("usage") or {}
    if usage:
        return usage.get("prompt_tokens"), usage.get("completion_tokens")

    for generation_list in getattr(response, "generations", []) or []:
        for generation in generation_list:
            message = getattr(generation, "message", None)
            metadata = getattr(message, "usage_metadata", None)
            if metadata:
                return metadata.get("input_tokens"), metadata.get("output_tokens")
    return None, None


class LlmCallLogger(BaseCallbackHandler):
    def __init__(self) -> None:
        self._started: dict[uuid.UUID, tuple[float, str]] = {}

    def _start(self, run_id: uuid.UUID, serialized: dict | None) -> None:
        model = ""
        if serialized:
            model = str(
                serialized.get("kwargs", {}).get("model_name")
                or serialized.get("kwargs", {}).get("model")
                or serialized.get("name")
                or ""
            )
        self._started[run_id] = (time.perf_counter(), model)

    def on_chat_model_start(self, serialized, messages, *, run_id, **kwargs) -> None:
        self._start(run_id, serialized)

    def on_llm_start(self, serialized, prompts, *, run_id, **kwargs) -> None:
        self._start(run_id, serialized)

    def on_llm_end(self, response, *, run_id, **kwargs) -> None:
        started = self._started.pop(run_id, None)
        if started is None:
            return
        started_at, model = started
        prompt_tokens, completion_tokens = _token_usage(response)
        logger.info(
            "llm call",
            model=model,
            duration_ms=round((time.perf_counter() - started_at) * 1000, 1),
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
        )

    def on_llm_error(self, error: BaseException, *, run_id, **kwargs) -> None:
        started = self._started.pop(run_id, None)
        duration_ms = (
            round((time.perf_counter() - started[0]) * 1000, 1) if started else None
        )
        logger.warning("llm call failed", error=type(error).__name__, duration_ms=duration_ms)


llm_call_logger = LlmCallLogger()