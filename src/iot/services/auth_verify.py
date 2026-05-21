from fastapi import HTTPException

from iot.api.security import _claims_grant_admin, authenticate_human_token
from iot.config.settings import Settings
from iot.core.container import AppContainer
from iot.domain.models.edge_auth import AuthVerifyRequest, AuthVerifyResponse


class AuthVerifyError(Exception):
    """Authentication or policy failure for the verify endpoint."""

    def __init__(self, detail: str, *, status_code: int = 401) -> None:
        self.detail = detail
        self.status_code = status_code
        super().__init__(detail)


def _roles_from_claims(claims: dict) -> list[str]:
    roles: list[str] = []
    if claims.get("admin") is True:
        roles.append("admin")
    scope = claims.get("scope", "")
    if isinstance(scope, str) and "admin" in scope.split():
        if "admin" not in roles:
            roles.append("admin")
    if isinstance(scope, list):
        for item in scope:
            if item == "admin" and "admin" not in roles:
                roles.append("admin")
    return roles


def _path_requires_admin(path: str, explicit: bool) -> bool:
    if not explicit:
        return False
    if path.startswith("/api/v1/health"):
        return False
    if path.startswith("/api/v1/telemetry"):
        return False
    return path.startswith("/api/v1/tenants") or path.startswith("/internal/")


async def verify_for_gateway(
    payload: AuthVerifyRequest,
    *,
    settings: Settings,
    container: AppContainer,
) -> AuthVerifyResponse:
    if not container.auth_providers:
        raise AuthVerifyError("OAuth providers not configured", status_code=503)

    try:
        context = await authenticate_human_token(
            payload.token,
            container.auth_providers,
            settings=settings,
            session_revocation=container.session_revocation,
        )
    except HTTPException as exc:
        raise AuthVerifyError(str(exc.detail), status_code=exc.status_code) from exc

    if _path_requires_admin(payload.path, payload.require_admin):
        if settings.oauth_require_admin_claim and not _claims_grant_admin(context.claims):
            raise AuthVerifyError("Admin privileges required", status_code=403)

    return AuthVerifyResponse(
        subject=context.sub,
        provider=context.provider,
        tenant_id=str(context.tenant_id) if context.tenant_id else None,
        roles=_roles_from_claims(context.claims),
    )
