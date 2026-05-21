from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from iot.adapters.auth.memory_session_revocation import InMemorySessionRevocationAdapter
from iot.adapters.auth.stub_oauth import StubAuthProvider
from iot.adapters.tenant.memory import InMemoryTenantRegistryAdapter
from iot.api.app import create_app
from iot.api.security import authenticate_human_token
from iot.config.settings import Settings
from iot.core.bootstrap import build_device_credentials
from iot.core.container import AppContainer
from iot.ports.auth import AuthProviderPort


class TenantScopedAuthProvider(AuthProviderPort):
    """Test provider that embeds tenant_id in JWT claims."""

    provider_name = "test-tenant"

    def __init__(self, tenant_id: UUID, *, token: str = "tenant-session-token") -> None:
        self._tenant_id = tenant_id
        self._token = token

    async def verify_token(self, token: str) -> dict[str, Any]:
        if token != self._token:
            raise ValueError("Invalid token")
        return {
            "sub": "tenant-user",
            "tenant_id": str(self._tenant_id),
            "email": "user@tenant.example",
        }


def _register_tenant(client: TestClient, headers: dict[str, str]) -> str:
    slug = f"sess-{uuid4().hex[:8]}"
    response = client.post(
        "/api/v1/tenants",
        json={"name": "Session Test Co", "slug": slug},
        headers=headers,
    )
    assert response.status_code == 201
    return response.json()["id"]


@pytest.mark.asyncio
async def test_revoked_tenant_token_rejected(settings: Settings):
    tenant_id = uuid4()
    revocation = InMemorySessionRevocationAdapter()
    provider = TenantScopedAuthProvider(tenant_id)
    await revocation.revoke_tenant(tenant_id)

    with pytest.raises(HTTPException) as exc_info:
        await authenticate_human_token(
            "tenant-session-token",
            [provider],
            settings=settings,
            session_revocation=revocation,
        )
    assert exc_info.value.status_code == 401
    assert "revoked" in exc_info.value.detail.lower()


@pytest.mark.asyncio
async def test_admin_token_without_tenant_id_works_when_tenant_revoked(settings: Settings):
    tenant_id = uuid4()
    revocation = InMemorySessionRevocationAdapter()
    await revocation.revoke_tenant(tenant_id)
    admin = StubAuthProvider(accepted_token=settings.oauth_stub_token)

    ctx = await authenticate_human_token(
        settings.oauth_stub_token,
        [admin],
        settings=settings,
        session_revocation=revocation,
    )
    assert ctx.tenant_id is None


def test_revoke_tenant_sessions_endpoint(client, admin_auth_headers):
    tenant_id = _register_tenant(client, admin_auth_headers)
    response = client.post(
        f"/api/v1/tenants/{tenant_id}/sessions/revoke",
        headers=admin_auth_headers,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["tenant_id"] == tenant_id
    assert body["revoked"] is True


@pytest.mark.asyncio
async def test_revoked_tenant_scoped_token_rejected_after_revoke_endpoint(
    client,
    admin_auth_headers,
    settings: Settings,
):
    tenant_id = UUID(_register_tenant(client, admin_auth_headers))
    client.post(
        f"/api/v1/tenants/{tenant_id}/sessions/revoke",
        headers=admin_auth_headers,
    )
    provider = TenantScopedAuthProvider(tenant_id)
    revocation = client.app.state.container.session_revocation

    with pytest.raises(HTTPException) as exc_info:
        await authenticate_human_token(
            "tenant-session-token",
            [provider],
            settings=settings,
            session_revocation=revocation,
        )
    assert exc_info.value.status_code == 401
    assert "revoked" in exc_info.value.detail.lower()


@pytest.mark.asyncio
async def test_clear_revocation_restores_tenant_sessions(settings: Settings):
    tenant_id = uuid4()
    revocation = InMemorySessionRevocationAdapter()
    provider = TenantScopedAuthProvider(tenant_id)

    await revocation.revoke_tenant(tenant_id)
    with pytest.raises(HTTPException):
        await authenticate_human_token(
            "tenant-session-token",
            [provider],
            settings=settings,
            session_revocation=revocation,
        )

    await revocation.clear_tenant(tenant_id)
    ctx = await authenticate_human_token(
        "tenant-session-token",
        [provider],
        settings=settings,
        session_revocation=revocation,
    )
    assert ctx.tenant_id == tenant_id


def test_revoke_unknown_tenant_returns_404(client, admin_auth_headers):
    tenant_id = uuid4()
    response = client.post(
        f"/api/v1/tenants/{tenant_id}/sessions/revoke",
        headers=admin_auth_headers,
    )
    assert response.status_code == 404


def test_revoke_without_session_service_returns_503(settings, admin_auth_headers):
    container = AppContainer(
        device_credentials=build_device_credentials(settings, cache=None),
        tenant_registry=InMemoryTenantRegistryAdapter(),
        session_revocation=None,
        auth_providers=[StubAuthProvider(accepted_token=settings.oauth_stub_token)],
    )
    app = create_app(settings=settings, container=container)
    tenant_id = uuid4()

    with TestClient(app) as test_client:
        response = test_client.post(
            f"/api/v1/tenants/{tenant_id}/sessions/revoke",
            headers=admin_auth_headers,
        )
    assert response.status_code == 503
