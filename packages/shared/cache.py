"""
Redis cache abstraction for ACE.

Usage:
    from packages.shared.cache import CacheService

    cache = CacheService(redis_client)
    await cache.set("lessons", "unit:abc123", lesson_json, ttl=86400)
    data = await cache.get("lessons", "unit:abc123")
"""
import json
from typing import Any, Optional

import redis.asyncio as aioredis

from packages.shared.logging import get_logger

log = get_logger(__name__)

# Default TTLs (seconds)
TTL_LESSON_CONTENT = 86_400       # 24 hours
TTL_LEARNER_PROFILE = 300         # 5 minutes
TTL_CURRICULUM_PLAN = 600         # 10 minutes
TTL_SESSION_STATE = 3_600         # 1 hour


class CacheService:
    """
    Thin wrapper around redis.asyncio that adds:
      - Namespace-prefixed keys  → prevent cross-service collisions
      - JSON serialization       → store/retrieve dicts transparently
      - Structured logging       → every hit/miss/set logged
    """

    def __init__(self, client: aioredis.Redis, namespace: str = "ace") -> None:
        self._client = client
        self._ns = namespace

    def _key(self, category: str, key: str) -> str:
        return f"{self._ns}:{category}:{key}"

    async def get(self, category: str, key: str) -> Optional[Any]:
        full_key = self._key(category, key)
        raw = await self._client.get(full_key)
        if raw is None:
            log.debug("cache_miss", key=full_key)
            return None
        log.debug("cache_hit", key=full_key)
        return json.loads(raw)

    async def set(
        self,
        category: str,
        key: str,
        value: Any,
        ttl: int = TTL_LESSON_CONTENT,
    ) -> None:
        full_key = self._key(category, key)
        serialized = json.dumps(value, default=str)
        await self._client.setex(full_key, ttl, serialized)
        log.debug("cache_set", key=full_key, ttl=ttl)

    async def delete(self, category: str, key: str) -> int:
        full_key = self._key(category, key)
        result: int = await self._client.delete(full_key)
        log.debug("cache_delete", key=full_key, deleted=result)
        return result

    async def exists(self, category: str, key: str) -> bool:
        full_key = self._key(category, key)
        count: int = await self._client.exists(full_key)
        return count > 0

    async def ping(self) -> bool:
        """Health check — returns True if Redis is reachable."""
        try:
            return await self._client.ping()
        except Exception:
            return False


async def create_redis_client(redis_url: str) -> aioredis.Redis:
    """Create a connection-pooled async Redis client."""
    client: aioredis.Redis = aioredis.from_url(
        redis_url,
        encoding="utf-8",
        decode_responses=True,
        socket_connect_timeout=5,
        socket_timeout=5,
    )
    return client
