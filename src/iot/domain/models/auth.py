from uuid import UUID

from pydantic import BaseModel


class DeviceAuthContext(BaseModel):
    """Authenticated device identity returned after API key verification."""

    device_id: UUID
    tenant_id: UUID
