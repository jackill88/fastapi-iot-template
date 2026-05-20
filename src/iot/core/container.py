from dataclasses import dataclass, field

from iot.ports.auth import AuthProviderPort, DeviceCredentialPort
from iot.ports.cache import CachePort
from iot.ports.messaging import MessageBrokerPort
from iot.ports.storage import (
    DeviceRegistryPort,
    ObjectStoragePort,
    TelemetryRepositoryPort,
)


@dataclass
class AppContainer:
    """
    Dependency injection container for port implementations.

    Adapters are wired here at application startup (Phase 2–4).
    """

    message_broker: MessageBrokerPort | None = None
    device_registry: DeviceRegistryPort | None = None
    telemetry_repository: TelemetryRepositoryPort | None = None
    object_storage: ObjectStoragePort | None = None
    cache: CachePort | None = None
    device_credentials: DeviceCredentialPort | None = None
    auth_providers: list[AuthProviderPort] = field(default_factory=list)
