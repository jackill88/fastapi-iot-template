from dataclasses import dataclass, field

from iot.ports.auth import AuthProviderPort, DeviceCredentialPort
from iot.ports.files import FileStoragePort
from iot.ports.cache import CachePort
from iot.ports.messaging import MessageBrokerPort
from iot.ports.storage import (
    DeviceRegistryPort,
    ObjectStoragePort,
    TelemetryRepositoryPort,
)
from iot.ports.edge import EdgeAuthPort
from iot.ports.session import SessionRevocationPort
from iot.ports.tenant import TenantRegistryPort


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
    tenant_registry: TenantRegistryPort | None = None
    file_storage: FileStoragePort | None = None
    session_revocation: SessionRevocationPort | None = None
    edge_auth: EdgeAuthPort | None = None
    auth_providers: list[AuthProviderPort] = field(default_factory=list)
    redis_client: object | None = field(default=None, repr=False)

    async def shutdown(self) -> None:
        if self.redis_client is not None:
            await self.redis_client.aclose()
