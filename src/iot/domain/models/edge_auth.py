from pydantic import BaseModel, Field


class AuthVerifyRequest(BaseModel):
    """Body for gateway external auth (ext_authz / auth_request)."""

    token: str = ""
    path: str = Field(..., min_length=1)
    method: str = Field(default="GET", min_length=1)
    require_admin: bool = True


class AuthVerifyResponse(BaseModel):
    """Headers the gateway should forward to upstream FastAPI."""

    subject: str
    provider: str
    tenant_id: str | None = None
    roles: list[str] = Field(default_factory=list)

    def to_forward_headers(self) -> dict[str, str]:
        headers = {
            "X-Auth-Verified": "true",
            "X-Auth-Subject": self.subject,
            "X-Auth-Provider": self.provider,
        }
        if self.tenant_id:
            headers["X-Auth-Tenant-Id"] = self.tenant_id
        if self.roles:
            headers["X-Auth-Roles"] = ",".join(self.roles)
        return headers
