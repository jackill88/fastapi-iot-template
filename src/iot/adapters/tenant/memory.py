from uuid import UUID

from iot.domain.models.tenant import Tenant, TenantCreate
from iot.ports.tenant import TenantRegistryPort


class InMemoryTenantRegistryAdapter(TenantRegistryPort):
    """In-process tenant store for development and tests."""

    def __init__(self) -> None:
        self._by_slug: dict[str, Tenant] = {}
        self._by_id: dict[UUID, Tenant] = {}

    async def get_by_slug(self, slug: str) -> Tenant | None:
        return self._by_slug.get(slug.lower())

    async def get_by_id(self, tenant_id: UUID) -> Tenant | None:
        return self._by_id.get(tenant_id)

    async def create(self, data: TenantCreate) -> Tenant:
        slug = data.slug.lower()
        tenant = Tenant(name=data.name, slug=slug)
        self._by_slug[slug] = tenant
        self._by_id[tenant.id] = tenant
        return tenant
