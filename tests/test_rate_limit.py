from __future__ import annotations

import pytest

from data_concierge_app.integrations.rate_limit import AsyncRateLimiter, build_rate_limiter


class FakeClock:
    """Deterministic monotonic clock; sleeping advances time instead of waiting."""

    def __init__(self) -> None:
        self.now = 0.0
        self.sleeps: list[float] = []

    def monotonic(self) -> float:
        return self.now

    async def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


def test_disabled_for_non_positive_rate() -> None:
    assert not AsyncRateLimiter(0).enabled
    assert not AsyncRateLimiter(-5).enabled
    assert AsyncRateLimiter(1000).enabled


def test_min_interval_seconds() -> None:
    assert AsyncRateLimiter(3600).min_interval_seconds == pytest.approx(1.0)
    assert AsyncRateLimiter(1000).min_interval_seconds == pytest.approx(3.6)


@pytest.mark.asyncio
async def test_acquire_spaces_back_to_back_calls() -> None:
    clock = FakeClock()
    limiter = AsyncRateLimiter(3600, sleep=clock.sleep, monotonic=clock.monotonic)

    await limiter.acquire()  # first call is immediate
    await limiter.acquire()  # second must wait one interval
    await limiter.acquire()  # third waits another interval

    assert clock.sleeps == [pytest.approx(1.0), pytest.approx(1.0)]


@pytest.mark.asyncio
async def test_acquire_no_sleep_when_caller_is_already_slow() -> None:
    clock = FakeClock()
    limiter = AsyncRateLimiter(3600, sleep=clock.sleep, monotonic=clock.monotonic)

    await limiter.acquire()
    clock.now += 5.0  # simulate a slow request that already exceeded the interval
    await limiter.acquire()

    assert clock.sleeps == []


@pytest.mark.asyncio
async def test_idle_gap_does_not_bank_burst_credit() -> None:
    clock = FakeClock()
    limiter = AsyncRateLimiter(3600, sleep=clock.sleep, monotonic=clock.monotonic)

    await limiter.acquire()
    clock.now += 100.0  # long idle period
    await limiter.acquire()  # no credit banked, but next call after this must still wait
    await limiter.acquire()

    assert clock.sleeps == [pytest.approx(1.0)]


@pytest.mark.asyncio
async def test_disabled_limiter_never_sleeps() -> None:
    clock = FakeClock()
    limiter = AsyncRateLimiter(0, sleep=clock.sleep, monotonic=clock.monotonic)

    await limiter.acquire()
    await limiter.acquire()

    assert clock.sleeps == []


def test_build_rate_limiter() -> None:
    assert build_rate_limiter(None) is None
    assert build_rate_limiter(0) is None
    assert build_rate_limiter(-1) is None
    limiter = build_rate_limiter(1000)
    assert limiter is not None
    assert limiter.enabled
