from abc import ABC, abstractmethod
from typing import Any

from iot.domain.models.auth import DeviceAuthContext


class AuthProviderPort(ABC):
    """OAuth JWT verification for human users and dashboards."""

    @abstractmethod
    async def verify_token(self, token: str) -> dict[str, Any]:
        """Verify OAuth JWT token and return decoded claims/user context."""


class DeviceCredentialPort(ABC):
    """High-throughput API key authentication for IoT devices."""

    @abstractmethod
    async def authenticate_device(
        self,
        device_id: str,
        secret_key: str,
    ) -> DeviceAuthContext | None:
        """Verify API key and return device identity, or None if invalid."""

    @abstractmethod
    async def register_key(self, device_id: str, tenant_id: str) -> str:
        """Generate and store a new secure API key/secret pair for a device."""
