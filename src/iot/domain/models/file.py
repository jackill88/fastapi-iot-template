from datetime import UTC, datetime
from uuid import UUID

from pydantic import BaseModel, Field


class StoredFile(BaseModel):
    """Metadata for a file stored on behalf of a tenant."""

    tenant_id: UUID
    storage_key: str
    original_filename: str
    content_type: str | None = None
    size_bytes: int = Field(..., ge=0)
    stored_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    relative_path: str | None = Field(
        default=None,
        description="Path relative to storage root (debugging / local prototype).",
    )
