from redis.asyncio import Redis

from iot.adapters.auth.cached_credentials import CachedDeviceCredentialAdapter
from iot.adapters.auth.hmac_credentials import HmacDeviceCredentialAdapter
from iot.adapters.auth.memory_session_revocation import InMemorySessionRevocationAdapter
from iot.adapters.auth.redis_session_revocation import RedisSessionRevocationAdapter
from iot.adapters.auth.stub_oauth import StubAuthProvider
from iot.adapters.cache.memory import InMemoryCacheAdapter
from iot.adapters.cache.redis import RedisCacheAdapter
from iot.adapters.edge.header_identity import HeaderEdgeAuthAdapter
from iot.adapters.storage.local import LocalFileStorageAdapter
from iot.adapters.tenant.memory import InMemoryTenantRegistryAdapter
from iot.config.settings import Settings
from iot.core.container import AppContainer
from iot.ports.auth import AuthProviderPort, DeviceCredentialPort
from iot.ports.cache import CachePort
from iot.ports.session import SessionRevocationPort


def build_device_credentials(
    settings: Settings,
    cache: CachePort | None,
) -> DeviceCredentialPort:
    inner = HmacDeviceCredentialAdapter(pepper=settings.auth_pepper)
    if cache is None:
        return inner
    return CachedDeviceCredentialAdapter(
        inner,
        cache,
        ttl_seconds=settings.device_auth_cache_ttl_seconds,
    )


def build_auth_providers(settings: Settings) -> list[AuthProviderPort]:
    providers: list[AuthProviderPort] = []
    if settings.oauth_stub_enabled:
        providers.append(
            StubAuthProvider(accepted_token=settings.oauth_stub_token),
        )
    return providers


def build_cache(settings: Settings, redis_client: Redis | None) -> CachePort | None:
    if redis_client is not None:
        return RedisCacheAdapter(redis_client)
    if settings.device_auth_cache_enabled:
        return InMemoryCacheAdapter()
    return None


def build_session_revocation(
    settings: Settings,
    redis_client: Redis | None,
) -> SessionRevocationPort:
    if redis_client is not None:
        return RedisSessionRevocationAdapter(
            redis_client,
            fail_closed=settings.auth_redis_fail_closed,
        )
    return InMemorySessionRevocationAdapter()


def build_container(settings: Settings) -> AppContainer:
    redis_client: Redis | None = None
    if settings.redis_url:
        redis_client = Redis.from_url(settings.redis_url, decode_responses=True)

    cache = build_cache(settings, redis_client)
    return AppContainer(
        device_credentials=build_device_credentials(settings, cache),
        cache=cache,
        tenant_registry=InMemoryTenantRegistryAdapter(),
        file_storage=LocalFileStorageAdapter(settings.file_storage_path),
        session_revocation=build_session_revocation(settings, redis_client),
        edge_auth=HeaderEdgeAuthAdapter(),
        auth_providers=build_auth_providers(settings),
        redis_client=redis_client,
    )
