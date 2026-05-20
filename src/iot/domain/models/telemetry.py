from datetime import UTC, datetime
from uuid import UUID

from pydantic import BaseModel, Field


class TelemetryIngest(BaseModel):
    """Payload accepted at the ingestion API edge."""

    device_id: UUID
    tenant_id: UUID
    timestamp: datetime | None = Field(
        default=None,
        description="Device-reported time; server time used when omitted.",
    )
    metrics: dict = Field(default_factory=dict)
    tags: dict[str, str] = Field(default_factory=dict)


class TelemetryRecord(TelemetryIngest):
    """Normalized record published to the broker and persisted by workers."""

    received_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    def to_broker_payload(self) -> dict:
        return self.model_dump(mode="json")
