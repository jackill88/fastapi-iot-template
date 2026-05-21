from uuid import UUID

from iot.core.container import AppContainer
from iot.domain.models.session import TenantSessionRevocation
from iot.ports.session import SessionRevocationPort
from iot.ports.tenant import TenantRegistryPort
from iot.services.tenant_files import TenantNotFoundError


class TenantSessionService:
    """Revokes or restores tenant-scoped OAuth JWT sessions."""

    def __init__(
        self,
        registry: TenantRegistryPort,
        session_revocation: SessionRevocationPort,
    ) -> None:
        self._registry = registry
        self._session_revocation = session_revocation

    async def _ensure_tenant_exists(self, tenant_id: UUID) -> None:
        tenant = await self._registry.get_by_id(tenant_id)
        if tenant is None:
            raise TenantNotFoundError(tenant_id)

    async def revoke(self, tenant_id: UUID) -> TenantSessionRevocation:
        await self._ensure_tenant_exists(tenant_id)
        await self._session_revocation.revoke_tenant(tenant_id)
        return TenantSessionRevocation(tenant_id=tenant_id)

    async def clear_revocation(self, tenant_id: UUID) -> dict:
        await self._ensure_tenant_exists(tenant_id)
        await self._session_revocation.clear_tenant(tenant_id)
        return {"tenant_id": str(tenant_id), "revoked": False}


def build_tenant_session_service(
    container: AppContainer,
) -> TenantSessionService | None:
    if container.tenant_registry is None or container.session_revocation is None:
        return None
    return TenantSessionService(
        container.tenant_registry,
        container.session_revocation,
    )
