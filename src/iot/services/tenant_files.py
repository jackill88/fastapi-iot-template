from uuid import UUID

from iot.config.settings import Settings
from iot.core.container import AppContainer
from iot.domain.models.file import StoredFile
from iot.ports.files import FileStoragePort
from iot.ports.tenant import TenantRegistryPort


class TenantNotFoundError(Exception):
    """Raised when the target tenant does not exist."""

    def __init__(self, tenant_id: UUID) -> None:
        self.tenant_id = tenant_id
        super().__init__(f"Tenant not found: {tenant_id}")


class FileTooLargeError(Exception):
    """Raised when upload exceeds configured max size."""

    def __init__(self, size_bytes: int, max_bytes: int) -> None:
        self.size_bytes = size_bytes
        self.max_bytes = max_bytes
        super().__init__(f"File size {size_bytes} exceeds limit {max_bytes}")


class TenantFileUploadService:
    """Uploads arbitrary files for a tenant after registry validation."""

    def __init__(
        self,
        registry: TenantRegistryPort,
        file_storage: FileStoragePort,
        *,
        max_upload_bytes: int,
    ) -> None:
        self._registry = registry
        self._file_storage = file_storage
        self._max_upload_bytes = max_upload_bytes

    async def upload(
        self,
        tenant_id: UUID,
        *,
        filename: str,
        data: bytes,
        content_type: str | None,
    ) -> StoredFile:
        if len(data) > self._max_upload_bytes:
            raise FileTooLargeError(len(data), self._max_upload_bytes)

        tenant = await self._registry.get_by_id(tenant_id)
        if tenant is None:
            raise TenantNotFoundError(tenant_id)

        return await self._file_storage.store(
            tenant_id,
            filename=filename,
            data=data,
            content_type=content_type,
        )


def build_tenant_file_upload_service(
    container: AppContainer,
    settings: Settings,
) -> TenantFileUploadService | None:
    if container.tenant_registry is None or container.file_storage is None:
        return None
    return TenantFileUploadService(
        container.tenant_registry,
        container.file_storage,
        max_upload_bytes=settings.file_upload_max_bytes,
    )
