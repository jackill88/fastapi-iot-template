from typing import Annotated

from fastapi import Depends, HTTPException, Request, status

from iot.api.security import authenticate_request
from iot.config.settings import Settings
from iot.core.container import AppContainer
from iot.domain.models.auth import DeviceAuthContext
from iot.ports.auth import DeviceCredentialPort
from iot.services.telemetry import TelemetryIngestionService, build_telemetry_service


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
