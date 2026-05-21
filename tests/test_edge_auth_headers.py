from uuid import uuid4

from fastapi.testclient import TestClient

from iot.api.app import create_app
from iot.config.settings import Settings
from iot.core.bootstrap import build_container


def _edge_headers() -> dict[str, str]:
    return {
        "X-Auth-Verified": "true",
        "X-Auth-Subject": "edge-admin",
        "X-Auth-Provider": "stub",
        "X-Auth-Roles": "admin",
    }


def test_edge_headers_allow_tenant_create_without_bearer():
    settings = Settings(
        auth_pepper="test",
        device_auth_cache_enabled=False,
        trust_edge_auth=True,
        oauth_require_admin_claim=True,
    )
    app = create_app(settings=settings, container=build_container(settings))

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/tenants",
            json={"name": "Edge Co", "slug": f"edge-{uuid4().hex[:8]}"},
            headers=_edge_headers(),
        )

    assert response.status_code == 201


def test_edge_headers_missing_verified_falls_back_to_401():
    settings = Settings(
        auth_pepper="test",
        device_auth_cache_enabled=False,
        trust_edge_auth=True,
        edge_auth_require_verified_header=True,
        oauth_stub_enabled=True,
        oauth_stub_token="test-admin-token",
    )
    app = create_app(settings=settings, container=build_container(settings))

    headers = _edge_headers()
    del headers["X-Auth-Verified"]

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/tenants",
            json={"name": "No Verified", "slug": f"nv-{uuid4().hex[:8]}"},
            headers=headers,
        )

    assert response.status_code == 401


def test_edge_headers_rejected_when_trust_disabled():
    settings = Settings(
        auth_pepper="test",
        device_auth_cache_enabled=False,
        trust_edge_auth=False,
        oauth_stub_enabled=True,
        oauth_stub_token="test-admin-token",
    )
    app = create_app(settings=settings, container=build_container(settings))

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/tenants",
            json={"name": "Fallback", "slug": f"fb-{uuid4().hex[:8]}"},
            headers=_edge_headers(),
        )

    assert response.status_code == 401
