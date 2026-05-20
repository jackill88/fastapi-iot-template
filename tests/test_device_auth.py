from uuid import uuid4

import pytest

from iot.adapters.auth.hmac_credentials import HmacDeviceCredentialAdapter
from iot.api.app import create_app
from iot.config.settings import Settings
from iot.core.bootstrap import build_container


@pytest.mark.asyncio
async def test_register_and_authenticate():
    adapter = HmacDeviceCredentialAdapter(pepper="test-pepper")
    device_id = str(uuid4())
    tenant_id = str(uuid4())

    secret = await adapter.register_key(device_id, tenant_id)
    context = await adapter.authenticate_device(device_id, secret)

    assert context is not None
    assert str(context.device_id) == device_id
    assert str(context.tenant_id) == tenant_id
    assert await adapter.authenticate_device(device_id, "wrong-key") is None


def test_health_endpoint_unauthenticated(client):
    response = client.get("/api/v1/health")
    assert response.status_code == 200


def test_telemetry_requires_auth(client):
    response = client.post(
        "/api/v1/telemetry",
        json={
            "device_id": str(uuid4()),
            "tenant_id": str(uuid4()),
            "metrics": {"temp": 22.5},
        },
    )
    assert response.status_code == 401


def test_telemetry_rejects_invalid_credentials(client, device_api_key):
    response = client.post(
        "/api/v1/telemetry",
        headers={
            "X-Device-Id": device_api_key["device_id"],
            "X-API-Key": "invalid-secret",
        },
        json={
            "device_id": device_api_key["device_id"],
            "tenant_id": device_api_key["tenant_id"],
            "metrics": {"temp": 22.5},
        },
    )
    assert response.status_code == 401


def test_telemetry_rejects_payload_mismatch(client, device_api_key):
    response = client.post(
        "/api/v1/telemetry",
        headers={
            "X-Device-Id": device_api_key["device_id"],
            "X-API-Key": device_api_key["api_key"],
        },
        json={
            "device_id": device_api_key["device_id"],
            "tenant_id": str(uuid4()),
            "metrics": {"temp": 22.5},
        },
    )
    assert response.status_code == 403


def test_telemetry_accepts_valid_auth_without_broker(client, device_api_key):
    response = client.post(
        "/api/v1/telemetry",
        headers={
            "X-Device-Id": device_api_key["device_id"],
            "X-API-Key": device_api_key["api_key"],
        },
        json={
            "device_id": device_api_key["device_id"],
            "tenant_id": device_api_key["tenant_id"],
            "metrics": {"temp": 22.5},
        },
    )
    assert response.status_code == 503


def test_bearer_authorization_scheme(client, device_api_key):
    response = client.post(
        "/api/v1/telemetry",
        headers={
            "X-Device-Id": device_api_key["device_id"],
            "Authorization": f"Bearer {device_api_key['api_key']}",
        },
        json={
            "device_id": device_api_key["device_id"],
            "tenant_id": device_api_key["tenant_id"],
            "metrics": {"temp": 22.5},
        },
    )
    assert response.status_code == 503


@pytest.mark.asyncio
async def test_cached_adapter_uses_cache(settings):
    settings = settings.model_copy(update={"device_auth_cache_enabled": True})
    container = build_container(settings)
    adapter = container.device_credentials

    device_id = str(uuid4())
    tenant_id = str(uuid4())
    secret = await adapter.register_key(device_id, tenant_id)
    first = await adapter.authenticate_device(device_id, secret)
    second = await adapter.authenticate_device(device_id, secret)
    assert first == second


def test_health_uses_default_container():
    from fastapi.testclient import TestClient

    client = TestClient(create_app())
    assert client.get("/api/v1/health").status_code == 200
