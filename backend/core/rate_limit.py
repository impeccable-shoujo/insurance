import asyncio
import time
from dataclasses import dataclass

from core.config import settings
from core.exceptions import TooManyRequestsError


@dataclass
class FailureRecord:
    failures: int
    locked_until: float
    last_seen: float


class LoginRateLimiter:
    def __init__(self, max_failures: int, lockout_seconds: int) -> None:
        self.max_failures = max_failures
        self.lockout_seconds = lockout_seconds
        self.records: dict[tuple[str, str], FailureRecord] = {}
        self.lock = asyncio.Lock()

    async def check(self, key: tuple[str, str]) -> None:
        now = time.monotonic()
        async with self.lock:
            self.purge(now)
            record = self.records.get(key)
            if record is not None and record.locked_until > now:
                raise TooManyRequestsError()

    async def record_failure(self, key: tuple[str, str]) -> None:
        now = time.monotonic()
        async with self.lock:
            record = self.records.get(key)
            failures = record.failures + 1 if record else 1
            locked_until = now + self.lockout_seconds if failures >= self.max_failures else 0.0
            self.records[key] = FailureRecord(failures, locked_until, now)

    async def record_success(self, key: tuple[str, str]) -> None:
        async with self.lock:
            self.records.pop(key, None)

    def purge(self, now: float) -> None:
        stale_after = max(self.lockout_seconds, 3600)
        expired = [
            key
            for key, record in self.records.items()
            if (record.locked_until and record.locked_until <= now)
            or now - record.last_seen > stale_after
        ]
        for key in expired:
            del self.records[key]


login_limiter = LoginRateLimiter(
    max_failures=settings.login_max_failures,
    lockout_seconds=settings.login_lockout_minutes * 60,
)
