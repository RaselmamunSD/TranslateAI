"""Optional Redis client with seamless in-memory fallback for desktop mode."""

from __future__ import annotations

import contextlib
import json
import time
from typing import Any

from app.core.logging import get_logger

logger = get_logger("linguabridge.redis")


class CacheClient:
    """Thin async key-value cache backed by Redis when configured, else memory."""

    def __init__(self, redis_url: str = "") -> None:
        self.redis_url = redis_url
        self._redis: Any = None
        self._memory: dict[str, tuple[float | None, str]] = {}

    async def connect(self) -> None:
        if not self.redis_url:
            return
        try:
            import redis.asyncio as aioredis

            client = aioredis.from_url(self.redis_url, decode_responses=True)
            await client.ping()
            self._redis = client
            logger.info("Connected to Redis cache")
        except Exception as exc:
            logger.warning("Redis unavailable; using in-memory cache fallback", error=str(exc))
            self._redis = None

    async def close(self) -> None:
        if self._redis is not None:
            with contextlib.suppress(Exception):
                await self._redis.close()
            self._redis = None

    @property
    def is_redis_connected(self) -> bool:
        return self._redis is not None

    async def get_json(self, key: str) -> Any | None:
        if self._redis is not None:
            raw = await self._redis.get(key)
            return json.loads(raw) if raw else None
        item = self._memory.get(key)
        if not item:
            return None
        expires_at, raw = item
        if expires_at is not None and time.monotonic() > expires_at:
            self._memory.pop(key, None)
            return None
        return json.loads(raw)

    async def set_json(self, key: str, value: Any, ttl_sec: int | None = None) -> None:
        raw = json.dumps(value)
        if self._redis is not None:
            await self._redis.set(key, raw, ex=ttl_sec)
            return
        expires_at = (time.monotonic() + ttl_sec) if ttl_sec else None
        self._memory[key] = (expires_at, raw)

    async def delete(self, key: str) -> None:
        if self._redis is not None:
            await self._redis.delete(key)
            return
        self._memory.pop(key, None)
