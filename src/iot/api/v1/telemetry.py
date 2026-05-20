from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from iot.api.dependencies import get_telemetry_service, require_device_auth
from iot.api.security import ensure_payload_matches_auth
from iot.domain.models.auth import DeviceAuthContext
from iot.domain.models.telemetry import TelemetryIngest
from iot.services.telemetry import TelemetryIngestionService

router = APIRouter()


@router.post(
    "/telemetry",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Ingest device telemetry",
    description=(
        "Accepts telemetry and publishes to the message broker. "
        "Returns 202 immediately; persistence is handled asynchronously by workers."
    ),
)
async def ingest_telemetry(
    payload: TelemetryIngest,
    auth: Annotated[DeviceAuthContext, Depends(require_device_auth)],
    service: Annotated[TelemetryIngestionService | None, Depends(get_telemetry_service)],
) -> dict:
    ensure_payload_matches_auth(
        auth,
        device_id=payload.device_id,
        tenant_id=payload.tenant_id,
    )
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Message broker not configured",
        )
    record = await service.ingest(payload)
    return {
        "accepted": True,
        "device_id": str(record.device_id),
        "tenant_id": str(record.tenant_id),
        "received_at": record.received_at.isoformat(),
    }


@router.get("/telemetry/{device_id}")
async def query_telemetry_range(
    device_id: UUID,
    start_time: str,
    end_time: str,
    auth: Annotated[DeviceAuthContext, Depends(require_device_auth)],
) -> dict:
    if auth.device_id != device_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot query telemetry for a different device",
        )
    """Placeholder for Phase 4 — query hot/warm time-series store."""
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Telemetry query not implemented; wire TelemetryRepositoryPort in Phase 4",
    )
