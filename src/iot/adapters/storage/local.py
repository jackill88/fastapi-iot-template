import re
from pathlib import Path
from uuid import UUID, uuid4

from iot.domain.models.file import StoredFile
from iot.ports.files import FileStoragePort

_UNSAFE_FILENAME = re.compile(r"[^\w.\-]")


def sanitize_filename(filename: str) -> str:
    """Return a safe basename for storage (no path components)."""
    basename = Path(filename).name.strip()
    if not basename or basename in {".", ".."}:
        raise ValueError("Invalid filename")
    if ".." in basename:
        raise ValueError("Invalid filename")
    safe = _UNSAFE_FILENAME.sub("_", basename)
    return safe or "upload"


def build_storage_key(filename: str) -> str:
    return f"{uuid4()}_{sanitize_filename(filename)}"


class LocalFileStorageAdapter(FileStoragePort):
    """Prototype file storage on the local filesystem."""

    def __init__(self, base_path: str | Path) -> None:
        self._base = Path(base_path).resolve()

    def _tenant_dir(self, tenant_id: UUID) -> Path:
        return self._base / "tenants" / str(tenant_id)

    def _file_path(self, tenant_id: UUID, storage_key: str) -> Path:
        key = Path(storage_key).name
        if key != storage_key or ".." in storage_key:
            raise ValueError("Invalid storage key")
        return self._tenant_dir(tenant_id) / key

    async def store(
        self,
        tenant_id: UUID,
        *,
        filename: str,
        data: bytes,
        content_type: str | None,
    ) -> StoredFile:
        storage_key = build_storage_key(filename)
        safe_name = sanitize_filename(filename)
        target = self._file_path(tenant_id, storage_key)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        relative = str(target.relative_to(self._base))
        return StoredFile(
            tenant_id=tenant_id,
            storage_key=storage_key,
            original_filename=safe_name,
            content_type=content_type,
            size_bytes=len(data),
            relative_path=relative,
        )

    async def delete(self, tenant_id: UUID, storage_key: str) -> bool:
        target = self._file_path(tenant_id, storage_key)
        if not target.is_file():
            return False
        target.unlink()
        return True
