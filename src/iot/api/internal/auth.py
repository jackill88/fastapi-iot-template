from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status

from iot.api.dependencies import get_container, get_settings
from iot.config.settings import Settings
from iot.core.container import AppContainer
from iot.domain.models.edge_auth import AuthVerifyRequest, AuthVerifyResponse
from iot.services.auth_verify import AuthVerifyError, verify_for_gateway

router = APIRouter()


def _extract_token(request: Request, body: AuthVerifyRequest) -> str:
    if body.token:
        return body.token.strip()
    authorization = request.headers.get("Authorization", "")
    if authorization.lower().startswith("bearer "):
        return authorization[7:].strip()
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Missing bearer token",
    )


@router.post(
    "/auth/verify",
    response_model=AuthVerifyResponse,
    summary="Gateway external auth verification",
    description=(
        "Validates OAuth JWT, checks tenant session revocation, and returns identity "
        "headers for the gateway to forward. Intended for in-cluster ext_authz only."
    ),
    responses={
        401: {"description": "Invalid or revoked token"},
        403: {"description": "Valid token but insufficient privileges"},
        503: {"description": "Auth stack not configured"},
    },
)
async def verify_auth(
    request: Request,
    payload: AuthVerifyRequest,
    settings: Annotated[Settings, Depends(get_settings)],
    container: Annotated[AppContainer, Depends(get_container)],
) -> Response:
    if not settings.internal_auth_enabled:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Internal auth verification is disabled",
        )

    verify_payload = payload.model_copy(
        update={"token": _extract_token(request, payload)},
    )
    try:
        result = await verify_for_gateway(
            verify_payload,
            settings=settings,
            container=container,
        )
    except AuthVerifyError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    return Response(
        status_code=status.HTTP_200_OK,
        headers=result.to_forward_headers(),
        media_type="application/json",
        content=result.model_dump_json(),
    )
