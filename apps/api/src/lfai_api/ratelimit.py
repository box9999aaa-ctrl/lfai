"""Fixed-window rate limiter: Redis when reachable, in-process fallback otherwise."""

from __future__ import annotations

import logging
import time
from typing import Protocol

import redis.asyncio as aioredis

logger = logging.getLogger("lfai.ratelimit")


class RateLimiter(Protocol):
    async def hit(self, key: str, *, limit: int, window_seconds: int) -> bool:
        """Register one attempt; return True if it is allowed, False if over the limit."""
        ...


class InMemoryRateLimiter:
    """Per-process limiter. Also the safety net if Redis is down (fail bounded, not open)."""

    def __init__(self) -> None:
        self._buckets: dict[str, tuple[float, int]] = {}

    async def hit(self, key: str, *, limit: int, window_seconds: int) -> bool:
        now = time.monotonic()
        started, count = self._buckets.get(key, (now, 0))
        if now - started >= window_seconds:
            started, count = now, 0
        count += 1
        self._buckets[key] = (started, count)
        if len(self._buckets) > 10_000:
            self._buckets = {k: v for k, v in self._buckets.items() if now - v[0] < window_seconds}
        return count <= limit


class RedisRateLimiter:
    def __init__(self, redis_url: str, fallback: RateLimiter | None = None) -> None:
        self._client = aioredis.from_url(  # type: ignore[no-untyped-call]
            redis_url, socket_connect_timeout=0.5, socket_timeout=0.5
        )
        self._fallback = fallback or InMemoryRateLimiter()

    async def hit(self, key: str, *, limit: int, window_seconds: int) -> bool:
        redis_key = f"rl:{key}"
        try:
            count = await self._client.incr(redis_key)
            if count == 1:
                await self._client.expire(redis_key, window_seconds)
            return int(count) <= limit
        except Exception:
            logger.warning("rate limiter: redis unavailable, using in-process fallback")
            return await self._fallback.hit(key, limit=limit, window_seconds=window_seconds)

    async def aclose(self) -> None:
        await self._client.aclose()
