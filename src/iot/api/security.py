from dataclasses import dataclass
from uuid import UUID

from fastapi import HTTPException, Request, status

from iot.domain.models.auth import DeviceAuthContext
from iot.ports.auth import DeviceCredentialPort


@dataclass(frozen=True)
class DeviceApiKeyCredentials:
    device_id: str
    api_key: str


def extract_device_credentials(request: Request) -> DeviceApiKeyCredentials | None:
    device_id = request.headers.get("X-Device-Id")
    api_key = request.headers.get("X-API-Key")

    if not api_key:
        authorization = request.headers.get("Authorization", "")
        if authorization.lower().startswith("bearer "):
            api_key = authorization[7:].strip()

    if not device_id or not api_key:
        return None
    return DeviceApiKeyCredentials(device_id=device_id.strip(), api_key=api_key.strip())


async def authenticate_request(
    request: Request,
    credentials: DeviceCredentialPort,
) -> DeviceAuthContext:
    extracted = extract_device_credentials(request)
    if extracted is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing device credentials. Provide X-Device-Id and X-API-Key headers.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        UUID(extracted.device_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid device id format",
        ) from exc

    context = await credentials.authenticate_device(
        extracted.device_id,
        extracted.api_key,
    )
    if context is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid device credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return context


def ensure_payload_matches_auth(
    auth: DeviceAuthContext,
    *,
    device_id: UUID,
    tenant_id: UUID,
) -> None:
    if auth.device_id != device_id or auth.tenant_id != tenant_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Telemetry payload does not match authenticated device",
        )
