"""Fixed-window rate limiting backed by the cache service."""

from __future__ import annotations

from dataclasses import dataclass

from src.core.cache import CacheService
from src.core.config import Settings


@dataclass(frozen=True)
class RateLimitResult:
    allowed: bool
    limit: int
    remaining: int
    window_seconds: int


class RateLimiter:
    def __init__(self, cache: CacheService, settings: Settings) -> None:
        self._cache = cache
        self._limit = settings.rate_limit_requests
        self._window = settings.rate_limit_window_seconds

    async def check(self, key: str) -> RateLimitResult:
        count = await self._cache.incr(f"app:ratelimit:{key}", self._window)
        return RateLimitResult(
            allowed=count <= self._limit,
            limit=self._limit,
            remaining=max(self._limit - count, 0),
            window_seconds=self._window,
        )
