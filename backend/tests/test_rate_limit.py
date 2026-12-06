import time

import pytest

from core.exceptions import TooManyRequestsError
from core.rate_limit import LoginRateLimiter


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
