from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from iot.api.app import create_app
from iot.config.settings import Settings
from iot.core.bootstrap import build_container


@pytest.fixture
def settings() -> Settings:
    return Settings(
        auth_pepper="test-pepper-not-for-production",
        device_auth_cache_enabled=False,
    )


@pytest.fixture
def app(settings: Settings):
    container = build_container(settings)
    return create_app(settings=settings, container=container)


@pytest.fixture
def client(app) -> TestClient:
    return TestClient(app)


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
