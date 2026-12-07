import asyncio
import json
import time
from dataclasses import dataclass
from typing import Any

from core.config import settings
from core.exceptions import QuotaExceededError, TooManyRequestsError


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


class RequestQuotaLimiter:
    """固定窗口计数限流，用于注册、对话等「按次数配额」的场景。

    与登录限流不同，这里统计的是成功请求数，窗口按时间整除切分；实现为
    进程内字典，多实例部署时由 RedisRequestQuotaLimiter 共享计数。
    """

    def __init__(self) -> None:
        self._counters: dict[tuple[str, int], int] = {}
        self._lock = asyncio.Lock()

    @staticmethod
    def _window(now: float, window_seconds: int) -> int:
        return int(now // window_seconds)

    async def hit(self, key: str, limit: int, window_seconds: int = 60) -> None:
        if limit <= 0:
            return
        now = time.monotonic()
        window = self._window(now, window_seconds)
        async with self._lock:
            self._purge(window)
            counter_key = (key, window)
            count = self._counters.get(counter_key, 0) + 1
            self._counters[counter_key] = count
        if count > limit:
            raise QuotaExceededError()

    def _purge(self, current_window: int) -> None:
        expired = [key for key in self._counters if key[1] < current_window]
        for key in expired:
            del self._counters[key]

    async def close(self) -> None:
        return None


class RedisRequestQuotaLimiter:
    """Redis 版的固定窗口限流：INCR + EXPIRE，多实例共享同一计数器。"""

    def __init__(self, redis: Any) -> None:
        self.redis = redis

    async def hit(self, key: str, limit: int, window_seconds: int = 60) -> None:
        if limit <= 0:
            return
        window = int(time.time() // window_seconds)
        redis_key = f"request_quota:{key}:{window}"
        count = int(await self.redis.incr(redis_key))
        if count == 1:
            await self.redis.expire(redis_key, window_seconds + 5)
        if count > limit:
            raise QuotaExceededError()

    async def close(self) -> None:
        await self.redis.aclose()


def create_quota_limiter() -> RequestQuotaLimiter | RedisRequestQuotaLimiter:
    if settings.redis_url:
        from redis.asyncio import Redis

        return RedisRequestQuotaLimiter(Redis.from_url(settings.redis_url))
    return RequestQuotaLimiter()


login_limiter = create_login_limiter()
quota_limiter = create_quota_limiter()
