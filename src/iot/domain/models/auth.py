from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class DeviceAuthContext(BaseModel):
    """Authenticated device identity returned after API key verification."""

    device_id: UUID
    tenant_id: UUID


class HumanAuthContext(BaseModel):
    """Authenticated human operator from OAuth JWT verification."""

    sub: str
    provider: str
    email: str | None = None
    tenant_id: UUID | None = None
    claims: dict[str, Any] = Field(default_factory=dict)
