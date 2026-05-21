from abc import ABC, abstractmethod
from uuid import UUID


class SessionRevocationPort(ABC):
    """Tracks tenant-scoped JWT sessions that must be treated as logged out."""

    @abstractmethod
    async def revoke_tenant(self, tenant_id: UUID) -> None:
        """Invalidate all bearer tokens carrying this tenant_id claim."""

    @abstractmethod
    async def clear_tenant(self, tenant_id: UUID) -> None:
        """Remove tenant from the revocation list (e.g. after re-provisioning)."""

    @abstractmethod
    async def is_tenant_revoked(self, tenant_id: UUID) -> bool:
        """Return True if tokens for this tenant must be rejected."""
