import time

import pytest

from core.exceptions import TooManyRequestsError
from core.rate_limit import LoginRateLimiter, RedisLoginRateLimiter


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
