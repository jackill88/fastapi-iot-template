from dataclasses import dataclass
from typing import Any
from uuid import UUID

from fastapi import HTTPException, Request, status

from iot.config.settings import Settings
from iot.domain.models.auth import DeviceAuthContext, HumanAuthContext
from iot.ports.auth import AuthProviderPort, DeviceCredentialPort
from iot.ports.session import SessionRevocationPort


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


def extract_bearer_token(request: Request) -> str | None:
    authorization = request.headers.get("Authorization", "")
    if authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
        return token or None
    return None


def _provider_name(provider: AuthProviderPort) -> str:
    return getattr(provider, "provider_name", provider.__class__.__name__)


def _tenant_id_from_claims(claims: dict[str, Any]) -> UUID | None:
    raw = claims.get("tenant_id")
    if raw is None:
        return None
    try:
        return UUID(str(raw))
    except ValueError:
        return None


async def _ensure_tenant_session_active(
    tenant_id: UUID,
    session_revocation: SessionRevocationPort | None,
) -> None:
    if session_revocation is None:
        return
    if await session_revocation.is_tenant_revoked(tenant_id):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session revoked for tenant",
            headers={"WWW-Authenticate": "Bearer"},
        )


def _claims_grant_admin(claims: dict[str, Any]) -> bool:
    if claims.get("admin") is True:
        return True
    scope = claims.get("scope", "")
    if isinstance(scope, str):
        return "admin" in scope.split()
    if isinstance(scope, list):
        return "admin" in scope
    return False


async def authenticate_human_token(
    token: str,
    providers: list[AuthProviderPort],
    *,
    settings: Settings,
    session_revocation: SessionRevocationPort | None = None,
) -> HumanAuthContext:
    if not providers:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="OAuth providers not configured",
        )

    last_error: Exception | None = None
    for provider in providers:
        try:
            claims = await provider.verify_token(token)
        except Exception as exc:
            last_error = exc
            continue

        sub = claims.get("sub")
        if not sub:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token: missing subject claim",
            )

        tenant_id = _tenant_id_from_claims(claims)
        if tenant_id is not None:
            await _ensure_tenant_session_active(tenant_id, session_revocation)

        return HumanAuthContext(
            sub=str(sub),
            email=claims.get("email"),
            provider=_provider_name(provider),
            tenant_id=tenant_id,
            claims=claims,
        )

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired OAuth token",
        headers={"WWW-Authenticate": "Bearer"},
    ) from last_error


async def authenticate_human(
    request: Request,
    providers: list[AuthProviderPort],
    *,
    settings: Settings,
    session_revocation: SessionRevocationPort | None = None,
) -> HumanAuthContext:
    token = extract_bearer_token(request)
    if token is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing OAuth bearer token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return await authenticate_human_token(
        token,
        providers,
        settings=settings,
        session_revocation=session_revocation,
    )
