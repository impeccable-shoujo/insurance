import time

import pytest

from core.exceptions import QuotaExceededError, TooManyRequestsError
from core.rate_limit import (
    LoginRateLimiter,
    RedisLoginRateLimiter,
    RedisRequestQuotaLimiter,
    RequestQuotaLimiter,
)


@pytest.mark.asyncio
async def test_failures_trigger_lockout_and_success_clears() -> None:
    limiter = LoginRateLimiter(max_failures=3, lockout_seconds=60)
    key = ("192.0.2.1", "demo")

    await limiter.check(key)
    await limiter.record_failure(key)
    await limiter.record_failure(key)
    await limiter.check(key)
    await limiter.record_failure(key)

    with pytest.raises(TooManyRequestsError):
        await limiter.check(key)

    await limiter.record_success(key)
    await limiter.check(key)


@pytest.mark.asyncio
async def test_keys_are_isolated_by_ip_and_account() -> None:
    limiter = LoginRateLimiter(max_failures=1, lockout_seconds=60)
    await limiter.record_failure(("192.0.2.1", "alice"))

    with pytest.raises(TooManyRequestsError):
        await limiter.check(("192.0.2.1", "alice"))
    await limiter.check(("192.0.2.2", "alice"))
    await limiter.check(("192.0.2.1", "bob"))


@pytest.mark.asyncio
async def test_expired_lock_is_purged() -> None:
    limiter = LoginRateLimiter(max_failures=1, lockout_seconds=60)
    key = ("192.0.2.1", "demo")
    await limiter.record_failure(key)

    now = time.monotonic()
    limiter.records[key].locked_until = now - 1
    limiter.purge(now)

    assert key not in limiter.records
    await limiter.check(key)


class FakeRedis:
    """内存版 Redis，实现 RedisLoginRateLimiter 用到的最小接口。"""

    def __init__(self) -> None:
        self.store: dict[str, str] = {}
        self.closed = False

    async def get(self, key: str):
        return self.store.get(key)

    async def set(self, key: str, value: str, ex: int | None = None):
        self.store[key] = value
        return True

    async def delete(self, key: str):
        return self.store.pop(key, None) is not None

    async def aclose(self) -> None:
        self.closed = True


@pytest.mark.asyncio
async def test_redis_limiter_locks_and_clears() -> None:
    redis = FakeRedis()
    limiter = RedisLoginRateLimiter(redis, max_failures=3, lockout_seconds=60)
    key = ("192.0.2.1", "demo")

    await limiter.record_failure(key)
    await limiter.record_failure(key)
    await limiter.check(key)
    await limiter.record_failure(key)

    with pytest.raises(TooManyRequestsError):
        await limiter.check(key)

    await limiter.record_success(key)
    await limiter.check(key)
    assert key not in redis.store


@pytest.mark.asyncio
async def test_redis_limiter_keys_are_isolated() -> None:
    redis = FakeRedis()
    limiter = RedisLoginRateLimiter(redis, max_failures=1, lockout_seconds=60)
    await limiter.record_failure(("192.0.2.1", "alice"))

    with pytest.raises(TooManyRequestsError):
        await limiter.check(("192.0.2.1", "alice"))
    await limiter.check(("192.0.2.2", "alice"))
    await limiter.check(("192.0.2.1", "bob"))


@pytest.mark.asyncio
async def test_redis_limiter_expired_lock_allows_check() -> None:
    import json

    redis = FakeRedis()
    limiter = RedisLoginRateLimiter(redis, max_failures=1, lockout_seconds=60)
    key = ("192.0.2.1", "demo")
    await limiter.record_failure(key)

    # 模拟锁定已过期：locked_until 回退到过去（Redis TTL 场景下记录仍在但已失效）
    data = json.loads(await redis.get(limiter._key(key)))
    data["locked_until"] = time.time() - 1
    await redis.set(limiter._key(key), json.dumps(data))

    await limiter.check(key)
    assert data["failures"] == 1

    await limiter.close()
    assert redis.closed


# --- 固定窗口配额限流（注册 / 对话） ---------------------------------------


@pytest.mark.asyncio
async def test_quota_blocks_after_limit() -> None:
    limiter = RequestQuotaLimiter()

    await limiter.hit("register:1.2.3.4", limit=2, window_seconds=3600)
    await limiter.hit("register:1.2.3.4", limit=2, window_seconds=3600)

    with pytest.raises(QuotaExceededError):
        await limiter.hit("register:1.2.3.4", limit=2, window_seconds=3600)


@pytest.mark.asyncio
async def test_quota_keys_are_isolated() -> None:
    limiter = RequestQuotaLimiter()
    await limiter.hit("chat:1", limit=1, window_seconds=60)

    with pytest.raises(QuotaExceededError):
        await limiter.hit("chat:1", limit=1, window_seconds=60)
    await limiter.hit("chat:2", limit=1, window_seconds=60)


@pytest.mark.asyncio
async def test_quota_resets_in_next_window(monkeypatch) -> None:
    limiter = RequestQuotaLimiter()
    clock = {"now": 1000.0}
    monkeypatch.setattr("core.rate_limit.time.monotonic", lambda: clock["now"])

    await limiter.hit("chat:1", limit=1, window_seconds=60)
    with pytest.raises(QuotaExceededError):
        await limiter.hit("chat:1", limit=1, window_seconds=60)

    clock["now"] += 61
    await limiter.hit("chat:1", limit=1, window_seconds=60)


@pytest.mark.asyncio
async def test_quota_zero_or_negative_limit_disables_check() -> None:
    limiter = RequestQuotaLimiter()

    for _ in range(5):
        await limiter.hit("chat:1", limit=0, window_seconds=60)


@pytest.mark.asyncio
async def test_redis_quota_uses_incr_and_expire() -> None:
    redis = FakeRedisQuota()
    limiter = RedisRequestQuotaLimiter(redis)

    await limiter.hit("chat:1", limit=2, window_seconds=60)
    await limiter.hit("chat:1", limit=2, window_seconds=60)

    with pytest.raises(QuotaExceededError):
        await limiter.hit("chat:1", limit=2, window_seconds=60)

    # 只在第一次自增时设置过期时间，避免每次都刷新 TTL 导致计数永不过期
    assert list(redis.expires.values()) == [65]

    await limiter.close()
    assert redis.closed


class FakeRedisQuota(FakeRedis):
    def __init__(self) -> None:
        super().__init__()
        self.expires: dict[str, int] = {}

    async def incr(self, key: str) -> int:
        value = int(self.store.get(key, "0")) + 1
        self.store[key] = str(value)
        return value

    async def expire(self, key: str, seconds: int) -> bool:
        self.expires[key] = seconds
        return True
