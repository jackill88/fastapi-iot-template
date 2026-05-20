import inspect

from iot.ports.auth import AuthProviderPort, DeviceCredentialPort
from iot.ports.cache import CachePort
from iot.ports.messaging import MessageBrokerPort
from iot.ports.storage import (
    DeviceRegistryPort,
    ObjectStoragePort,
    TelemetryRepositoryPort,
)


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
