import ipaddress
from uuid import UUID

from fastapi import Request

from iot.config.settings import Settings
from iot.domain.models.auth import HumanAuthContext
from iot.ports.edge import EdgeAuthPort

VERIFIED_HEADER = "X-Auth-Verified"
SUBJECT_HEADER = "X-Auth-Subject"
TENANT_HEADER = "X-Auth-Tenant-Id"
PROVIDER_HEADER = "X-Auth-Provider"
ROLES_HEADER = "X-Auth-Roles"


def _parse_roles(raw: str | None) -> list[str]:
    if not raw:
        return []
    return [part.strip() for part in raw.split(",") if part.strip()]


def _client_host(request: Request) -> str | None:
    if request.client is None:
        return None
    return request.client.host


def _is_trusted_source(request: Request, settings: Settings) -> bool:
    cidrs = settings.trusted_proxy_cidrs.strip()
    if not cidrs:
        return True
    host = _client_host(request)
    if host is None:
        return False
    try:
        addr = ipaddress.ip_address(host)
    except ValueError:
        return False
    for part in cidrs.split(","):
        part = part.strip()
        if not part:
            continue
        if addr in ipaddress.ip_network(part, strict=False):
            return True
    return False


class HeaderEdgeAuthAdapter(EdgeAuthPort):
    """Reads the vendor-neutral X-Auth-* header contract from the gateway."""

    def parse_forwarded_identity(
        self,
        request: Request,
        *,
        settings: Settings,
    ) -> HumanAuthContext | None:
        if not settings.trust_edge_auth:
            return None
        if not _is_trusted_source(request, settings):
            return None
        if settings.edge_auth_require_verified_header:
            if request.headers.get(VERIFIED_HEADER, "").lower() != "true":
                return None

        sub = request.headers.get(SUBJECT_HEADER)
        if not sub:
            return None

        tenant_id: UUID | None = None
        raw_tenant = request.headers.get(TENANT_HEADER)
        if raw_tenant:
            try:
                tenant_id = UUID(raw_tenant)
            except ValueError:
                return None

        roles = _parse_roles(request.headers.get(ROLES_HEADER))
        claims: dict = {"sub": sub}
        if tenant_id is not None:
            claims["tenant_id"] = str(tenant_id)
        if "admin" in roles:
            claims["admin"] = True
            claims["scope"] = "admin"

        return HumanAuthContext(
            sub=sub,
            email=None,
            provider=request.headers.get(PROVIDER_HEADER) or "edge",
            tenant_id=tenant_id,
            claims=claims,
        )
