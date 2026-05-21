from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from iot.adapters.auth.stub_oauth import StubAuthProvider
from iot.adapters.storage.local import LocalFileStorageAdapter, sanitize_filename
from iot.adapters.tenant.memory import InMemoryTenantRegistryAdapter
from iot.api.app import create_app
from iot.config.settings import Settings
from iot.core.bootstrap import build_auth_providers, build_device_credentials
from iot.core.container import AppContainer


def _register_tenant(client: TestClient, headers: dict[str, str], slug: str) -> str:
    response = client.post(
        "/api/v1/tenants",
        json={"name": "Test Co", "slug": slug},
        headers=headers,
    )
    assert response.status_code == 201
    return response.json()["id"]


def test_upload_without_auth_returns_401(client):
    tenant_id = str(uuid4())
    response = client.post(
        f"/api/v1/tenants/{tenant_id}/files",
        files={"file": ("test.txt", b"hello", "text/plain")},
    )
    assert response.status_code == 401


def test_upload_unknown_tenant_returns_404(client, admin_auth_headers):
    tenant_id = str(uuid4())
    response = client.post(
        f"/api/v1/tenants/{tenant_id}/files",
        files={"file": ("test.txt", b"hello", "text/plain")},
        headers=admin_auth_headers,
    )
    assert response.status_code == 404


def test_upload_success_persists_file(client, admin_auth_headers, settings):
    tenant_id = _register_tenant(client, admin_auth_headers, f"upload-{uuid4().hex[:8]}")
    content = b"file payload"
    response = client.post(
        f"/api/v1/tenants/{tenant_id}/files",
        files={"file": ("report.csv", content, "text/csv")},
        headers=admin_auth_headers,
    )
    assert response.status_code == 201
    body = response.json()
    assert body["tenant_id"] == tenant_id
    assert body["original_filename"] == "report.csv"
    assert body["size_bytes"] == len(content)
    assert body["content_type"] == "text/csv"
    assert body["storage_key"].endswith("_report.csv")

    disk_path = Path(settings.file_storage_path) / body["relative_path"]
    assert disk_path.is_file()
    assert disk_path.read_bytes() == content


def test_upload_duplicate_filenames_get_unique_keys(client, admin_auth_headers):
    tenant_id = _register_tenant(client, admin_auth_headers, f"dup-{uuid4().hex[:8]}")
    headers = admin_auth_headers
    first = client.post(
        f"/api/v1/tenants/{tenant_id}/files",
        files={"file": ("same.txt", b"one", "text/plain")},
        headers=headers,
    )
    second = client.post(
        f"/api/v1/tenants/{tenant_id}/files",
        files={"file": ("same.txt", b"two", "text/plain")},
        headers=headers,
    )
    assert first.status_code == 201
    assert second.status_code == 201
    assert first.json()["storage_key"] != second.json()["storage_key"]


def test_upload_file_too_large_returns_413(tmp_path, admin_auth_headers):
    settings = Settings(
        auth_pepper="test-pepper",
        device_auth_cache_enabled=False,
        oauth_stub_enabled=True,
        oauth_stub_token="test-admin-token",
        file_storage_path=str(tmp_path / "uploads"),
        file_upload_max_bytes=10,
    )
    container = AppContainer(
        device_credentials=build_device_credentials(settings, cache=None),
        tenant_registry=InMemoryTenantRegistryAdapter(),
        file_storage=LocalFileStorageAdapter(settings.file_storage_path),
        auth_providers=build_auth_providers(settings),
    )
    app = create_app(settings=settings, container=container)

    with TestClient(app) as test_client:
        tenant_id = _register_tenant(test_client, admin_auth_headers, "big-upload")
        response = test_client.post(
            f"/api/v1/tenants/{tenant_id}/files",
            files={"file": ("big.bin", b"x" * 20, "application/octet-stream")},
            headers=admin_auth_headers,
        )
    assert response.status_code == 413


def test_upload_sanitizes_path_traversal_filename(client, admin_auth_headers, settings):
    tenant_id = _register_tenant(client, admin_auth_headers, f"traversal-{uuid4().hex[:8]}")
    response = client.post(
        f"/api/v1/tenants/{tenant_id}/files",
        files={"file": ("../../etc/passwd", b"pwn", "text/plain")},
        headers=admin_auth_headers,
    )
    assert response.status_code == 201
    body = response.json()
    assert body["original_filename"] == sanitize_filename("../../etc/passwd")
    disk_path = Path(settings.file_storage_path) / "tenants" / tenant_id
    files_on_disk = list(disk_path.iterdir())
    assert len(files_on_disk) == 1
    assert ".." not in files_on_disk[0].name
    assert files_on_disk[0].read_bytes() == b"pwn"


def test_upload_without_file_storage_returns_503(settings, admin_auth_headers):
    container = AppContainer(
        device_credentials=build_device_credentials(settings, cache=None),
        tenant_registry=InMemoryTenantRegistryAdapter(),
        file_storage=None,
        auth_providers=[
            StubAuthProvider(accepted_token=settings.oauth_stub_token),
        ],
    )
    app = create_app(settings=settings, container=container)

    with TestClient(app) as test_client:
        tenant_id = _register_tenant(test_client, admin_auth_headers, "no-storage")
        response = test_client.post(
            f"/api/v1/tenants/{tenant_id}/files",
            files={"file": ("x.txt", b"x", "text/plain")},
            headers=admin_auth_headers,
        )
    assert response.status_code == 503
    assert "File storage" in response.json()["detail"]


def test_sanitize_filename_rejects_empty():
    with pytest.raises(ValueError, match="Invalid filename"):
        sanitize_filename("")
