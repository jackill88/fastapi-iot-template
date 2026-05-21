from uuid import uuid4

import pytest

fakeredis = pytest.importorskip("fakeredis")
from fakeredis.aioredis import FakeRedis

from iot.adapters.auth.redis_session_revocation import (
    REVOKED_TENANTS_KEY,
    RedisSessionRevocationAdapter,
)
from iot.adapters.cache.redis import RedisCacheAdapter


@pytest.fixture
async def fake_redis():
    client = FakeRedis(decode_responses=True)
    yield client
    await client.flushall()
    await client.aclose()


@pytest.mark.asyncio
async def test_redis_session_revocation(fake_redis):
    adapter = RedisSessionRevocationAdapter(fake_redis, fail_closed=True)
    tenant_id = uuid4()

    assert await adapter.is_tenant_revoked(tenant_id) is False
    await adapter.revoke_tenant(tenant_id)
    assert await adapter.is_tenant_revoked(tenant_id) is True
    await adapter.clear_tenant(tenant_id)
    assert await adapter.is_tenant_revoked(tenant_id) is False

    members = await fake_redis.smembers(REVOKED_TENANTS_KEY)
    assert members == set()


@pytest.mark.asyncio
async def test_redis_cache_adapter(fake_redis):
    cache = RedisCacheAdapter(fake_redis)
    await cache.set("k", "v", ttl_seconds=60)
    assert await cache.get("k") == "v"
    await cache.delete("k")
    assert await cache.get("k") is None
    assert await cache.increment("counter", ttl_seconds=10) == 1
    assert await cache.increment("counter", ttl_seconds=10) == 2
