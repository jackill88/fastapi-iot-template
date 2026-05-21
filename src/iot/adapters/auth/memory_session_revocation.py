from uuid import UUID

from iot.ports.session import SessionRevocationPort


class InMemorySessionRevocationAdapter(SessionRevocationPort):
    """In-process tenant session blocklist for development and tests."""

    def __init__(self) -> None:
        self._revoked: set[UUID] = set()

    async def revoke_tenant(self, tenant_id: UUID) -> None:
        self._revoked.add(tenant_id)

    async def clear_tenant(self, tenant_id: UUID) -> None:
        self._revoked.discard(tenant_id)

    async def is_tenant_revoked(self, tenant_id: UUID) -> bool:
        return tenant_id in self._revoked
