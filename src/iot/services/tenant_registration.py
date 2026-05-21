from iot.core.container import AppContainer
from iot.domain.models.tenant import Tenant, TenantCreate
from iot.ports.tenant import TenantRegistryPort


class TenantSlugExistsError(Exception):
    """Raised when a tenant slug is already registered."""

    def __init__(self, slug: str) -> None:
        self.slug = slug
        super().__init__(f"Tenant slug already exists: {slug}")


class TenantRegistrationService:
    """Registers new company tenants in the metadata store."""

    def __init__(self, registry: TenantRegistryPort) -> None:
        self._registry = registry

    async def register(self, data: TenantCreate) -> Tenant:
        slug = data.slug.lower()
        existing = await self._registry.get_by_slug(slug)
        if existing is not None:
            raise TenantSlugExistsError(slug)
        return await self._registry.create(
            TenantCreate(name=data.name, slug=slug),
        )


def build_tenant_registration_service(
    container: AppContainer,
) -> TenantRegistrationService | None:
    if container.tenant_registry is None:
        return None
    return TenantRegistrationService(container.tenant_registry)
