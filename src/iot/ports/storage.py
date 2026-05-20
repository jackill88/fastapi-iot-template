from abc import ABC, abstractmethod
from typing import Any


class DeviceRegistryPort(ABC):
    """Metadata store for registered devices."""

    @abstractmethod
    async def get_by_id(self, device_id: str) -> dict[str, Any] | None:
        """Fetch metadata for a registered device."""

    @abstractmethod
    async def register_device(self, device_data: dict[str, Any]) -> dict[str, Any]:
        """Add a new device to the registry."""


class TelemetryRepositoryPort(ABC):
    """Hot/warm time-series store for operational queries."""

    @abstractmethod
    async def save_batch(self, telemetry_records: list[dict[str, Any]]) -> bool:
        """Batch insert for high-throughput time-series metrics."""

    @abstractmethod
    async def query_range(
        self,
        device_id: str,
        start_time: str,
        end_time: str,
    ) -> list[dict[str, Any]]:
        """Retrieve metrics over a specific time interval."""


class ObjectStoragePort(ABC):
    """Cold/analytical data lake tier (S3, MinIO)."""

    @abstractmethod
    async def upload_batch(
        self,
        bucket_name: str,
        object_key: str,
        data: bytes,
        content_type: str = "application/x-parquet",
    ) -> bool:
        """Upload compressed, batched telemetry (Parquet or JSONL)."""

    @abstractmethod
    async def generate_presigned_url(
        self,
        bucket_name: str,
        object_key: str,
        expiration_seconds: int = 3600,
    ) -> str:
        """Generate a secure download link for analytics pipelines."""
