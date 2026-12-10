"""Repro for issue #4: ChatRequest.message accepts whitespace-only strings."""
from uuid import uuid4

from pydantic import ValidationError

from modules.chat.schemas import ChatRequest

failures = []
for blank in ("   ", "\n", " \t ", "\t", "\n\n", " \r\n "):
    try:
        ChatRequest(thread_id=uuid4(), message=blank)
    except ValidationError:
        continue
    failures.append(blank)

if failures:
    print(f"BUG: whitespace-only messages accepted: {failures!r}")
    raise SystemExit(1)
print("OK: whitespace-only messages rejected")
