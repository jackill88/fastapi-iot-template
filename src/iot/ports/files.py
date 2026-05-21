from abc import ABC, abstractmethod
from uuid import UUID

from iot.domain.models.file import StoredFile


class FileStoragePort(ABC):
    """Tenant-scoped arbitrary file storage (local disk, S3, etc.)."""

    @abstractmethod
    async def store(
        self,
        tenant_id: UUID,
        *,
        filename: str,
        data: bytes,
        content_type: str | None,
    ) -> StoredFile:
        """Persist file bytes and return storage metadata."""

    @abstractmethod
    async def delete(self, tenant_id: UUID, storage_key: str) -> bool:
        """Remove a stored file. Returns False if not found."""
