"""Async rate limiting for outbound third-party API calls (e.g. SerpApi 1000/hour)."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable

SECONDS_PER_HOUR = 3600.0


class AsyncRateLimiter:
    """Steady-pace throttle that caps request *starts* at ``max_per_hour``.

    Each :meth:`acquire` returns only once enough time has elapsed since the prior
    grant to keep the long-run rate at or below ``max_per_hour`` (one request every
    ``3600 / max_per_hour`` seconds). The spacing is steady rather than bursty, which
    keeps us safely under sliding- and fixed-window hourly caps. Idle gaps do not bank
    credit, so a quiet period cannot be followed by a burst.

    An :class:`asyncio.Lock` serializes callers, so the limiter is also correct when
    shared across concurrent tasks. ``max_per_hour <= 0`` disables throttling entirely.
    """

    def __init__(
        self,
        max_per_hour: float,
        *,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        self._min_interval = SECONDS_PER_HOUR / max_per_hour if max_per_hour and max_per_hour > 0 else 0.0
        self._sleep = sleep
        self._monotonic = monotonic
        self._lock = asyncio.Lock()
        self._next_allowed: float | None = None

    @property
    def enabled(self) -> bool:
        return self._min_interval > 0.0

    @property
    def min_interval_seconds(self) -> float:
        return self._min_interval

    async def acquire(self) -> None:
        """Block until the next request slot is available, then reserve it."""
        if self._min_interval <= 0.0:
            return
        async with self._lock:
            now = self._monotonic()
            if self._next_allowed is not None and self._next_allowed > now:
                await self._sleep(self._next_allowed - now)
                now = self._monotonic()
            self._next_allowed = now + self._min_interval


def build_rate_limiter(max_per_hour: float | int | None) -> AsyncRateLimiter | None:
    """Return a limiter for a positive hourly cap, or ``None`` when throttling is off."""
    if max_per_hour is None:
        return None
    limiter = AsyncRateLimiter(float(max_per_hour))
    return limiter if limiter.enabled else None
