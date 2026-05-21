from datetime import UTC, datetime
from uuid import UUID

from pydantic import BaseModel, Field


class TenantSessionRevocation(BaseModel):
    """Result of revoking JWT sessions for a tenant."""

    tenant_id: UUID
    revoked: bool = True
    revoked_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
