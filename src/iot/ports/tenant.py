from abc import ABC, abstractmethod
from uuid import UUID

from iot.domain.models.tenant import Tenant, TenantCreate


class TenantRegistryPort(ABC):
    """Metadata store for registered tenants (companies)."""

    @abstractmethod
    async def get_by_slug(self, slug: str) -> Tenant | None:
        """Fetch a tenant by URL-safe slug."""

    @abstractmethod
    async def get_by_id(self, tenant_id: UUID) -> Tenant | None:
        """Fetch a tenant by primary key."""

    @abstractmethod
    async def create(self, data: TenantCreate) -> Tenant:
        """Persist a new tenant."""
