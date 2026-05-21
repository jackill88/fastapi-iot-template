from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from iot.api.dependencies import get_tenant_session_service, require_edge_admin
from iot.domain.models.auth import HumanAuthContext
from iot.domain.models.session import TenantSessionRevocation
from iot.services.tenant_files import TenantNotFoundError
from iot.services.tenant_sessions import TenantSessionService

router = APIRouter()


@router.post(
    "/tenants/{tenant_id}/sessions/revoke",
    status_code=status.HTTP_200_OK,
    response_model=TenantSessionRevocation,
    summary="Revoke all JWT sessions for a tenant",
    description=(
        "Discards active bearer tokens that include a tenant_id claim matching this "
        "tenant. Global admin tokens without tenant_id are unaffected. "
        "Requires OAuth admin privileges."
    ),
)
async def revoke_tenant_sessions(
    tenant_id: UUID,
    _auth: Annotated[HumanAuthContext, Depends(require_edge_admin)],
    service: Annotated[TenantSessionService | None, Depends(get_tenant_session_service)],
) -> TenantSessionRevocation:
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Session revocation not configured",
        )
    try:
        return await service.revoke(tenant_id)
    except TenantNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Tenant not found: {exc.tenant_id}",
        ) from exc


@router.delete(
    "/tenants/{tenant_id}/sessions/revoke",
    status_code=status.HTTP_200_OK,
    summary="Clear tenant session revocation",
    description=(
        "Allows new tenant-scoped JWTs to authenticate again after a prior revoke. "
        "Does not re-issue tokens; clients must obtain fresh credentials."
    ),
)
async def clear_tenant_session_revocation(
    tenant_id: UUID,
    _auth: Annotated[HumanAuthContext, Depends(require_edge_admin)],
    service: Annotated[TenantSessionService | None, Depends(get_tenant_session_service)],
) -> dict:
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Session revocation not configured",
        )
    try:
        return await service.clear_revocation(tenant_id)
    except TenantNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Tenant not found: {exc.tenant_id}",
        ) from exc
