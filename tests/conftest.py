from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from iot.api.app import create_app
from iot.config.settings import Settings
from iot.core.bootstrap import build_container


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(
        auth_pepper="test-pepper-not-for-production",
        device_auth_cache_enabled=False,
        oauth_stub_enabled=True,
        oauth_stub_token="test-admin-token",
        file_storage_path=str(tmp_path / "uploads"),
    )


@pytest.fixture
def app(settings: Settings):
    container = build_container(settings)
    return create_app(settings=settings, container=container)


@pytest.fixture
def client(app) -> TestClient:
    return TestClient(app)


@pytest.fixture
def admin_auth_headers() -> dict[str, str]:
    return {"Authorization": "Bearer test-admin-token"}


@pytest.fixture
async def device_api_key(app):
    device_id = str(uuid4())
    tenant_id = str(uuid4())
    secret = await app.state.container.device_credentials.register_key(
        device_id,
        tenant_id,
    )
    return {
        "device_id": device_id,
        "tenant_id": tenant_id,
        "api_key": secret,
    }
