from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials

from iot.api.openapi import oauth_admin_bearer
from iot.api.security import (
    _claims_grant_admin,
    authenticate_human_token,
    authenticate_request,
)
from iot.config.settings import Settings
from iot.core.container import AppContainer
from iot.domain.models.auth import DeviceAuthContext, HumanAuthContext
from iot.ports.auth import AuthProviderPort, DeviceCredentialPort
from iot.ports.edge import EdgeAuthPort
from iot.ports.session import SessionRevocationPort
from iot.services.telemetry import TelemetryIngestionService, build_telemetry_service
from iot.services.tenant_files import (
    TenantFileUploadService,
    build_tenant_file_upload_service,
)
from iot.services.tenant_registration import (
    TenantRegistrationService,
    build_tenant_registration_service,
)
from iot.services.tenant_sessions import (
    TenantSessionService,
    build_tenant_session_service,
)


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_container(request: Request) -> AppContainer:
    return request.app.state.container


def get_device_credentials(
    container: Annotated[AppContainer, Depends(get_container)],
) -> DeviceCredentialPort:
    if container.device_credentials is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Device credential service not configured",
        )
    return container.device_credentials


async def require_device_auth(
    request: Request,
    credentials: Annotated[DeviceCredentialPort, Depends(get_device_credentials)],
) -> DeviceAuthContext:
    return await authenticate_request(request, credentials)


def get_telemetry_service(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
    container: Annotated[AppContainer, Depends(get_container)],
) -> TelemetryIngestionService | None:
    return build_telemetry_service(container, settings)


def get_auth_providers(
    container: Annotated[AppContainer, Depends(get_container)],
) -> list[AuthProviderPort]:
    return container.auth_providers


def get_session_revocation(
    container: Annotated[AppContainer, Depends(get_container)],
) -> SessionRevocationPort | None:
    return container.session_revocation


def get_edge_auth(
    container: Annotated[AppContainer, Depends(get_container)],
) -> EdgeAuthPort | None:
    return container.edge_auth


async def require_edge_admin(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
    edge_auth: Annotated[EdgeAuthPort | None, Depends(get_edge_auth)],
    bearer: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(oauth_admin_bearer),
    ],
    providers: Annotated[list[AuthProviderPort], Depends(get_auth_providers)],
    session_revocation: Annotated[
        SessionRevocationPort | None,
        Depends(get_session_revocation),
    ],
) -> HumanAuthContext:
    if edge_auth is not None:
        forwarded = edge_auth.parse_forwarded_identity(request, settings=settings)
        if forwarded is not None:
            if settings.oauth_require_admin_claim and not _claims_grant_admin(
                forwarded.claims,
            ):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Admin privileges required",
                )
            return forwarded
    return await require_admin_auth(
        bearer=bearer,
        settings=settings,
        providers=providers,
        session_revocation=session_revocation,
    )


async def require_admin_auth(
    bearer: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(oauth_admin_bearer),
    ],
    settings: Annotated[Settings, Depends(get_settings)],
    providers: Annotated[list[AuthProviderPort], Depends(get_auth_providers)],
    session_revocation: Annotated[
        SessionRevocationPort | None,
        Depends(get_session_revocation),
    ],
) -> HumanAuthContext:
    if not providers:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="OAuth providers not configured",
        )
    if bearer is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing OAuth bearer token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    context = await authenticate_human_token(
        bearer.credentials,
        providers,
        settings=settings,
        session_revocation=session_revocation,
    )
    if settings.oauth_require_admin_claim and not _claims_grant_admin(context.claims):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required",
        )
    return context


def get_tenant_session_service(
    container: Annotated[AppContainer, Depends(get_container)],
) -> TenantSessionService | None:
    return build_tenant_session_service(container)


def get_tenant_registration_service(
    container: Annotated[AppContainer, Depends(get_container)],
) -> TenantRegistrationService | None:
    return build_tenant_registration_service(container)


def get_tenant_file_upload_service(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
    container: Annotated[AppContainer, Depends(get_container)],
) -> TenantFileUploadService | None:
    return build_tenant_file_upload_service(container, settings)
