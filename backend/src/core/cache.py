"""Redis backed cache with a graceful in-process fallback.

The fallback keeps the application usable (for development and degraded
production modes) when Redis is temporarily unavailable.
"""

from __future__ import annotations

import asyncio
import json
import time
from typing import Any

from redis.asyncio import Redis
from redis.exceptions import RedisError

from src.core.config import Settings
from src.core.logging import get_logger

logger = get_logger(__name__)


class InMemoryCache:
    """Small async-safe TTL cache used as a fallback backend."""

    def __init__(self) -> None:
        self._store: dict[str, tuple[str, float | None]] = {}
        self._lock = asyncio.Lock()

    def _purge_expired(self, now: float) -> None:
        expired = [
            key
            for key, (_, expires_at) in self._store.items()
            if expires_at is not None and expires_at <= now
        ]
        for key in expired:
            self._store.pop(key, None)

    async def get(self, key: str) -> str | None:
        async with self._lock:
            now = time.monotonic()
            self._purge_expired(now)
            item = self._store.get(key)
            return item[0] if item else None

    async def set(self, key: str, value: str, ttl: int | None) -> None:
        async with self._lock:
            expires_at = time.monotonic() + ttl if ttl else None
            self._store[key] = (value, expires_at)

    async def delete(self, key: str) -> None:
        async with self._lock:
            self._store.pop(key, None)

    async def incr(self, key: str, ttl: int) -> int:
        async with self._lock:
            now = time.monotonic()
            self._purge_expired(now)
            current = self._store.get(key)
            value = int(current[0]) + 1 if current else 1
            expires_at = current[1] if current else now + ttl
            self._store[key] = (str(value), expires_at)
            return value

    async def clear(self) -> None:
        async with self._lock:
            self._store.clear()


class CacheService:
    """Async cache facade over Redis with automatic fallback."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._redis: Redis | None = None
        self._redis_available = False
        self._fallback = InMemoryCache()
        self._warned = False

    @property
    def backend(self) -> str:
        if not self._settings.redis_enabled:
            return "memory"
        return "redis" if self._redis_available else "memory-fallback"

    async def startup(self) -> None:
        if not self._settings.redis_enabled:
            logger.info("Redis disabled; using in-memory cache")
            return
        try:
            client: Redis = Redis.from_url(
                self._settings.redis_url,
                decode_responses=True,
                socket_connect_timeout=3,
                socket_timeout=3,
            )
            await client.ping()
            self._redis = client
            self._redis_available = True
            logger.info("Redis cache connected")
        except (RedisError, OSError) as exc:
            self._redis_available = False
            self._redis = None
            logger.warning("Redis unavailable (%s); using in-memory fallback", exc)

    async def close(self) -> None:
        if self._redis is not None:
            try:
                await self._redis.aclose()
            except RedisError:  # pragma: no cover - shutdown safety
                pass
        self._redis = None
        self._redis_available = False

    async def ping(self) -> bool:
        if not self._settings.redis_enabled:
            return True
        if self._redis is None:
            return False
        try:
            return bool(await self._redis.ping())
        except RedisError:
            return False

    def _degrade(self, exc: Exception) -> None:
        self._redis_available = False
        if not self._warned:
            logger.warning("Redis operation failed (%s); falling back to memory", exc)
            self._warned = True

    async def get(self, key: str) -> str | None:
        if self._redis_available and self._redis is not None:
            try:
                return await self._redis.get(key)
            except RedisError as exc:
                self._degrade(exc)
        return await self._fallback.get(key)

    async def set(self, key: str, value: str, ttl: int | None = None) -> None:
        if self._redis_available and self._redis is not None:
            try:
                await self._redis.set(key, value, ex=ttl)
                return
            except RedisError as exc:
                self._degrade(exc)
        await self._fallback.set(key, value, ttl)

    async def delete(self, key: str) -> None:
        if self._redis_available and self._redis is not None:
            try:
                await self._redis.delete(key)
                return
            except RedisError as exc:
                self._degrade(exc)
        await self._fallback.delete(key)

    async def incr(self, key: str, ttl: int) -> int:
        if self._redis_available and self._redis is not None:
            try:
                count = await self._redis.incr(key)
                if count == 1:
                    await self._redis.expire(key, ttl)
                return int(count)
            except RedisError as exc:
                self._degrade(exc)
        return await self._fallback.incr(key, ttl)

    async def get_json(self, key: str) -> Any | None:
        raw = await self.get(key)
        if raw is None:
            return None
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return None

    async def set_json(self, key: str, value: Any, ttl: int | None = None) -> None:
        await self.set(key, json.dumps(value, default=str), ttl)

    async def clear(self) -> None:
        await self._fallback.clear()
        if self._redis_available and self._redis is not None:
            try:
                async for key in self._redis.scan_iter(match="app:*"):
                    await self._redis.delete(key)
            except RedisError as exc:
                self._degrade(exc)
