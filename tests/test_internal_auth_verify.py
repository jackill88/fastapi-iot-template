from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from iot.api.app import create_app
from iot.config.settings import Settings
from iot.core.bootstrap import build_container


def test_internal_verify_success_returns_forward_headers():
    settings = Settings(
        auth_pepper="test",
        device_auth_cache_enabled=False,
        oauth_stub_enabled=True,
        oauth_stub_token="verify-token",
        internal_auth_enabled=True,
    )
    app = create_app(settings=settings, container=build_container(settings))

    with TestClient(app) as client:
        response = client.post(
            "/internal/auth/verify",
            json={
                "token": "verify-token",
                "path": "/api/v1/tenants",
                "method": "POST",
                "require_admin": True,
            },
        )

    assert response.status_code == 200
    assert response.headers["X-Auth-Verified"] == "true"
    assert response.headers["X-Auth-Subject"] == "stub-admin"
    assert "admin" in response.headers.get("X-Auth-Roles", "")


def test_internal_verify_rejects_invalid_token():
    settings = Settings(
        auth_pepper="test",
        device_auth_cache_enabled=False,
        oauth_stub_token="verify-token",
        internal_auth_enabled=True,
    )
    app = create_app(settings=settings, container=build_container(settings))

    with TestClient(app) as client:
        response = client.post(
            "/internal/auth/verify",
            json={"token": "bad", "path": "/api/v1/tenants", "require_admin": True},
        )

    assert response.status_code == 401


def test_internal_verify_disabled_returns_404():
    settings = Settings(
        auth_pepper="test",
        device_auth_cache_enabled=False,
        internal_auth_enabled=False,
    )
    app = create_app(settings=settings, container=build_container(settings))

    with TestClient(app) as client:
        response = client.post(
            "/internal/auth/verify",
            json={"token": "x", "path": "/api/v1/tenants"},
        )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_internal_verify_revoked_tenant():
    from typing import Any

    from iot.adapters.auth.memory_session_revocation import (
        InMemorySessionRevocationAdapter,
    )
    from iot.ports.auth import AuthProviderPort

    tenant_id = uuid4()
    revocation = InMemorySessionRevocationAdapter()

    class TenantTokenProvider(AuthProviderPort):
        provider_name = "test"

        async def verify_token(self, token: str) -> dict[str, Any]:
            if token != "tenant-tok":
                raise ValueError("nope")
            return {"sub": "u1", "tenant_id": str(tenant_id)}

    settings = Settings(
        auth_pepper="test",
        device_auth_cache_enabled=False,
        oauth_stub_enabled=False,
        internal_auth_enabled=True,
        oauth_require_admin_claim=False,
    )
    container = build_container(settings)
    container.auth_providers = [TenantTokenProvider()]
    container.session_revocation = revocation
    await revocation.revoke_tenant(tenant_id)

    app = create_app(settings=settings, container=container)

    with TestClient(app) as client:
        response = client.post(
            "/internal/auth/verify",
            json={
                "token": "tenant-tok",
                "path": "/api/v1/tenants",
                "require_admin": False,
            },
        )

    assert response.status_code == 401
