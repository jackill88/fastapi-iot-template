from redis.asyncio import Redis

from iot.ports.cache import CachePort


class RedisCacheAdapter(CachePort):
    """Distributed cache backed by Redis."""

    def __init__(self, client: Redis) -> None:
        self._client = client

    @classmethod
    def from_url(cls, url: str) -> "RedisCacheAdapter":
        return cls(Redis.from_url(url, decode_responses=True))

    async def close(self) -> None:
        await self._client.aclose()

    async def get(self, key: str) -> str | None:
        return await self._client.get(key)

    async def set(self, key: str, value: str, ttl_seconds: int | None = None) -> None:
        if ttl_seconds is None:
            await self._client.set(key, value)
        else:
            await self._client.set(key, value, ex=ttl_seconds)

    async def delete(self, key: str) -> None:
        await self._client.delete(key)

    async def increment(self, key: str, ttl_seconds: int | None = None) -> int:
        count = await self._client.incr(key)
        if ttl_seconds is not None and count == 1:
            await self._client.expire(key, ttl_seconds)
        return int(count)
