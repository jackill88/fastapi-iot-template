from fastapi.testclient import TestClient

from iot.adapters.auth.stub_oauth import StubAuthProvider
from iot.adapters.tenant.memory import InMemoryTenantRegistryAdapter
from iot.api.app import create_app
from iot.config.settings import Settings
from iot.core.bootstrap import build_device_credentials
from iot.core.container import AppContainer


def test_register_tenant_without_auth_returns_401(client):
    response = client.post(
        "/api/v1/tenants",
        json={"name": "Acme Corp", "slug": "acme-corp"},
    )
    assert response.status_code == 401


def test_register_tenant_invalid_token_returns_401(client):
    response = client.post(
        "/api/v1/tenants",
        json={"name": "Acme Corp", "slug": "acme-corp"},
        headers={"Authorization": "Bearer wrong-token"},
    )
    assert response.status_code == 401


def test_register_tenant_success(client, admin_auth_headers):
    response = client.post(
        "/api/v1/tenants",
        json={"name": "Acme Corp", "slug": "acme-corp"},
        headers=admin_auth_headers,
    )
    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Acme Corp"
    assert body["slug"] == "acme-corp"
    assert body["is_active"] is True
    assert "id" in body
    assert "created_at" in body


def test_register_tenant_duplicate_slug_returns_409(client, admin_auth_headers):
    payload = {"name": "Acme Corp", "slug": "acme-dup"}
    first = client.post(
        "/api/v1/tenants",
        json=payload,
        headers=admin_auth_headers,
    )
    assert first.status_code == 201

    second = client.post(
        "/api/v1/tenants",
        json={"name": "Acme Duplicate", "slug": "acme-dup"},
        headers=admin_auth_headers,
    )
    assert second.status_code == 409


def test_register_tenant_without_registry_returns_503(settings: Settings):
    container = AppContainer(
        device_credentials=build_device_credentials(settings, cache=None),
        tenant_registry=None,
        auth_providers=[
            StubAuthProvider(accepted_token=settings.oauth_stub_token),
        ],
    )
    app = create_app(settings=settings, container=container)

    with TestClient(app) as test_client:
        response = test_client.post(
            "/api/v1/tenants",
            json={"name": "No Registry", "slug": "no-registry"},
            headers={"Authorization": "Bearer test-admin-token"},
        )
    assert response.status_code == 503
    assert "Tenant registry" in response.json()["detail"]


def test_register_tenant_without_oauth_providers_returns_503(settings: Settings):
    container = AppContainer(
        device_credentials=build_device_credentials(settings, cache=None),
        tenant_registry=InMemoryTenantRegistryAdapter(),
        auth_providers=[],
    )
    app = create_app(settings=settings, container=container)

    with TestClient(app) as test_client:
        response = test_client.post(
            "/api/v1/tenants",
            json={"name": "No OAuth", "slug": "no-oauth"},
            headers={"Authorization": "Bearer test-admin-token"},
        )
    assert response.status_code == 503
    assert "OAuth" in response.json()["detail"]
