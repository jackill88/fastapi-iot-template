import hashlib
from uuid import UUID

from iot.domain.models.auth import DeviceAuthContext
from iot.ports.auth import DeviceCredentialPort
from iot.ports.cache import CachePort


class CachedDeviceCredentialAdapter(DeviceCredentialPort):
    """Caches successful authentications to reduce repeated hash work at scale."""

    def __init__(
        self,
        inner: DeviceCredentialPort,
        cache: CachePort,
        *,
        ttl_seconds: int = 300,
    ) -> None:
        self._inner = inner
        self._cache = cache
        self._ttl_seconds = ttl_seconds

    async def authenticate_device(
        self,
        device_id: str,
        secret_key: str,
    ) -> DeviceAuthContext | None:
        cache_key = self._cache_key(device_id, secret_key)
        cached = await self._cache.get(cache_key)
        if cached:
            tenant_id_str, cached_device_id = cached.split(":", maxsplit=1)
            if cached_device_id == device_id:
                return DeviceAuthContext(
                    device_id=UUID(cached_device_id),
                    tenant_id=UUID(tenant_id_str),
                )

        context = await self._inner.authenticate_device(device_id, secret_key)
        if context is None:
            return None
        await self._cache.set(
            cache_key,
            f"{context.tenant_id}:{context.device_id}",
            ttl_seconds=self._ttl_seconds,
        )
        return context

    async def register_key(self, device_id: str, tenant_id: str) -> str:
        return await self._inner.register_key(device_id, tenant_id)

    def _cache_key(self, device_id: str, secret_key: str) -> str:
        fingerprint = hashlib.sha256(secret_key.encode("utf-8")).hexdigest()[:16]
        return f"device_auth:{device_id}:{fingerprint}"
