import asyncio
import json
import time
from dataclasses import dataclass
from typing import Any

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

    async def close(self) -> None:
        return None


class RedisLoginRateLimiter:
    """Redis 后端的登录限流，多实例部署时共享失败计数与锁定状态。

    时间基准使用 wall clock（time.time），保证跨进程/跨实例语义一致；
    记录通过 Redis TTL 自动过期，无需手动清理。
    """

    def __init__(self, redis: Any, max_failures: int, lockout_seconds: int) -> None:
        self.redis = redis
        self.max_failures = max_failures
        self.lockout_seconds = lockout_seconds
        self.ttl_seconds = max(lockout_seconds, 3600)

    @staticmethod
    def _key(key: tuple[str, str]) -> str:
        return f"login_rate_limit:{key[0]}:{key[1]}"

    async def _load(self, redis_key: str) -> FailureRecord | None:
        raw = await self.redis.get(redis_key)
        if raw is None:
            return None
        data = json.loads(raw)
        return FailureRecord(
            failures=int(data["failures"]),
            locked_until=float(data["locked_until"]),
            last_seen=float(data["last_seen"]),
        )

    async def check(self, key: tuple[str, str]) -> None:
        record = await self._load(self._key(key))
        if record is not None and record.locked_until > time.time():
            raise TooManyRequestsError()

    async def record_failure(self, key: tuple[str, str]) -> None:
        redis_key = self._key(key)
        now = time.time()
        record = await self._load(redis_key)
        failures = record.failures + 1 if record else 1
        locked_until = now + self.lockout_seconds if failures >= self.max_failures else 0.0
        await self.redis.set(
            redis_key,
            json.dumps(
                {
                    "failures": failures,
                    "locked_until": locked_until,
                    "last_seen": now,
                }
            ),
            ex=self.ttl_seconds,
        )

    async def record_success(self, key: tuple[str, str]) -> None:
        await self.redis.delete(self._key(key))

    async def close(self) -> None:
        await self.redis.aclose()


def create_login_limiter() -> LoginRateLimiter | RedisLoginRateLimiter:
    if settings.redis_url:
        from redis.asyncio import Redis

        return RedisLoginRateLimiter(
            Redis.from_url(settings.redis_url),
            max_failures=settings.login_max_failures,
            lockout_seconds=settings.login_lockout_minutes * 60,
        )
    return LoginRateLimiter(
        max_failures=settings.login_max_failures,
        lockout_seconds=settings.login_lockout_minutes * 60,
    )


login_limiter = create_login_limiter()
