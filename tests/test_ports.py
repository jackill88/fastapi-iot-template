import inspect

from iot.ports.auth import AuthProviderPort, DeviceCredentialPort
from iot.ports.files import FileStoragePort
from iot.ports.session import SessionRevocationPort
from iot.ports.cache import CachePort
from iot.ports.messaging import MessageBrokerPort
from iot.ports.storage import (
    DeviceRegistryPort,
    ObjectStoragePort,
    TelemetryRepositoryPort,
)
from iot.ports.tenant import TenantRegistryPort


def _assert_abstract_methods(port_class: type, expected_methods: set[str]) -> None:
    abstract = {
        name
        for name, method in inspect.getmembers(port_class)
        if getattr(method, "__isabstractmethod__", False)
    }
    assert abstract == expected_methods


def test_auth_ports_define_contract():
    _assert_abstract_methods(AuthProviderPort, {"verify_token"})
    _assert_abstract_methods(
        DeviceCredentialPort,
        {"authenticate_device", "register_key"},
    )


def test_messaging_port_define_contract():
    _assert_abstract_methods(MessageBrokerPort, {"publish", "subscribe"})


def test_storage_ports_define_contract():
    _assert_abstract_methods(DeviceRegistryPort, {"get_by_id", "register_device"})
    _assert_abstract_methods(
        TelemetryRepositoryPort,
        {"save_batch", "query_range"},
    )
    _assert_abstract_methods(
        ObjectStoragePort,
        {"upload_batch", "generate_presigned_url"},
    )


def test_cache_port_define_contract():
    _assert_abstract_methods(CachePort, {"get", "set", "delete", "increment"})


def test_tenant_registry_port_define_contract():
    _assert_abstract_methods(
        TenantRegistryPort,
        {"get_by_slug", "get_by_id", "create"},
    )


def test_file_storage_port_define_contract():
    _assert_abstract_methods(FileStoragePort, {"store", "delete"})


def test_session_revocation_port_define_contract():
    _assert_abstract_methods(
        SessionRevocationPort,
        {"revoke_tenant", "clear_tenant", "is_tenant_revoked"},
    )
