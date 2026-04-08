"""
Tests for CacheService (US-004).

Sprint 1 acceptance criteria:
  - get/set/delete with namespace prefixing
  - TTL expiry
  - Cache hit and miss
  - Health check via ping
"""
import pytest

from packages.shared.cache import CacheService


@pytest.mark.asyncio
async def test_set_and_get(cache_service: CacheService) -> None:
    """Set a value and retrieve it."""
    await cache_service.set("lessons", "unit:abc", {"title": "Intro to ML"}, ttl=60)
    result = await cache_service.get("lessons", "unit:abc")
    assert result is not None
    assert result["title"] == "Intro to ML"


@pytest.mark.asyncio
async def test_get_returns_none_on_miss(cache_service: CacheService) -> None:
    """Cache miss returns None."""
    result = await cache_service.get("lessons", "nonexistent-key")
    assert result is None


@pytest.mark.asyncio
async def test_delete_removes_value(cache_service: CacheService) -> None:
    """Deleted keys return None on subsequent get."""
    await cache_service.set("profiles", "user:123", {"name": "Alex"}, ttl=60)
    deleted = await cache_service.delete("profiles", "user:123")
    assert deleted == 1

    result = await cache_service.get("profiles", "user:123")
    assert result is None


@pytest.mark.asyncio
async def test_exists_returns_true_for_set_key(cache_service: CacheService) -> None:
    """exists() returns True for keys that were set."""
    await cache_service.set("sessions", "sess:1", {"state": "ACTIVE"}, ttl=60)
    assert await cache_service.exists("sessions", "sess:1") is True


@pytest.mark.asyncio
async def test_exists_returns_false_for_missing_key(cache_service: CacheService) -> None:
    """exists() returns False for keys that were never set."""
    assert await cache_service.exists("sessions", "missing") is False


@pytest.mark.asyncio
async def test_ping_succeeds(cache_service: CacheService) -> None:
    """Ping returns True when Redis is reachable."""
    assert await cache_service.ping() is True


@pytest.mark.asyncio
async def test_namespace_isolation(fake_redis) -> None:
    """Two CacheService instances with different namespaces don't collide."""
    cache_a = CacheService(fake_redis, namespace="app_a")
    cache_b = CacheService(fake_redis, namespace="app_b")

    await cache_a.set("data", "key1", "value_a", ttl=60)
    await cache_b.set("data", "key1", "value_b", ttl=60)

    assert await cache_a.get("data", "key1") == "value_a"
    assert await cache_b.get("data", "key1") == "value_b"


@pytest.mark.asyncio
async def test_set_overwrites_existing_value(cache_service: CacheService) -> None:
    """Setting the same key twice overwrites the previous value."""
    await cache_service.set("plans", "plan:1", {"version": 1}, ttl=60)
    await cache_service.set("plans", "plan:1", {"version": 2}, ttl=60)

    result = await cache_service.get("plans", "plan:1")
    assert result["version"] == 2
