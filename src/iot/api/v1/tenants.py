from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from iot.api.dependencies import (
    get_tenant_registration_service,
    require_edge_admin,
)
from iot.domain.models.auth import HumanAuthContext
from iot.domain.models.tenant import Tenant, TenantCreate
from iot.services.tenant_registration import (
    TenantRegistrationService,
    TenantSlugExistsError,
)

router = APIRouter()


@router.post(
    "/tenants",
    status_code=status.HTTP_201_CREATED,
    response_model=Tenant,
    summary="Register a company (tenant)",
    description=(
        "Creates a new tenant for a company. Requires a valid OAuth bearer token "
        "with admin privileges."
    ),
    responses={
        401: {"description": "Missing or invalid OAuth bearer token"},
        403: {"description": "Token valid but missing admin privileges"},
    },
)
async def register_tenant(
    payload: TenantCreate,
    _auth: Annotated[HumanAuthContext, Depends(require_edge_admin)],
    service: Annotated[
        TenantRegistrationService | None,
        Depends(get_tenant_registration_service),
    ],
) -> Tenant:
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Tenant registry not configured",
        )
    try:
        return await service.register(payload)
    except TenantSlugExistsError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Tenant slug already exists: {exc.slug}",
        ) from exc
