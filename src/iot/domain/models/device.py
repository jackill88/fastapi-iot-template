from datetime import UTC, datetime
from enum import StrEnum
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class DeviceStatus(StrEnum):
    PROVISIONED = "provisioned"
    ACTIVE = "active"
    INACTIVE = "inactive"
    DECOMMISSIONED = "decommissioned"


class DeviceBase(BaseModel):
    tenant_id: UUID
    device_type: str = Field(..., min_length=1, max_length=128)
    external_id: str | None = Field(
        default=None,
        max_length=255,
        description="Optional identifier from the device firmware or OEM.",
    )
    metadata: dict = Field(default_factory=dict)


class DeviceCreate(DeviceBase):
    pass


class Device(DeviceBase):
    id: UUID = Field(default_factory=uuid4)
    status: DeviceStatus = DeviceStatus.PROVISIONED
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
