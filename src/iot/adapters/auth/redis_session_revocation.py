from uuid import UUID

from redis.asyncio import Redis

from iot.ports.session import SessionRevocationPort

REVOKED_TENANTS_KEY = "iot:tenants:revoked"


class RedisSessionRevocationAdapter(SessionRevocationPort):
    """Tenant session blocklist in a Redis SET (shared across API replicas)."""

    def __init__(self, client: Redis, *, fail_closed: bool = True) -> None:
        self._client = client
        self._fail_closed = fail_closed

    @classmethod
    def from_url(cls, url: str, *, fail_closed: bool = True) -> "RedisSessionRevocationAdapter":
        return cls(Redis.from_url(url, decode_responses=True), fail_closed=fail_closed)

    async def close(self) -> None:
        await self._client.aclose()

    async def revoke_tenant(self, tenant_id: UUID) -> None:
        await self._client.sadd(REVOKED_TENANTS_KEY, str(tenant_id))

    async def clear_tenant(self, tenant_id: UUID) -> None:
        await self._client.srem(REVOKED_TENANTS_KEY, str(tenant_id))

    async def is_tenant_revoked(self, tenant_id: UUID) -> bool:
        try:
            return bool(await self._client.sismember(REVOKED_TENANTS_KEY, str(tenant_id)))
        except Exception:
            if self._fail_closed:
                return True
            raise
