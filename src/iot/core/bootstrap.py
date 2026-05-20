from iot.adapters.auth.cached_credentials import CachedDeviceCredentialAdapter
from iot.adapters.auth.hmac_credentials import HmacDeviceCredentialAdapter
from iot.adapters.cache.memory import InMemoryCacheAdapter
from iot.config.settings import Settings
from iot.core.container import AppContainer
from iot.ports.auth import DeviceCredentialPort


def build_device_credentials(
    settings: Settings,
    cache: InMemoryCacheAdapter | None,
) -> DeviceCredentialPort:
    inner = HmacDeviceCredentialAdapter(pepper=settings.auth_pepper)
    if cache is None:
        return inner
    return CachedDeviceCredentialAdapter(
        inner,
        cache,
        ttl_seconds=settings.device_auth_cache_ttl_seconds,
    )


def build_container(settings: Settings) -> AppContainer:
    cache = (
        InMemoryCacheAdapter()
        if settings.device_auth_cache_enabled
        else None
    )
    return AppContainer(
        device_credentials=build_device_credentials(settings, cache),
        cache=cache,
    )
