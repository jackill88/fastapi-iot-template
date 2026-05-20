from abc import ABC, abstractmethod
from typing import Any


class CachePort(ABC):
    """Distributed cache for auth tokens, device credential lookups, and rate limits."""

    @abstractmethod
    async def get(self, key: str) -> str | None:
        pass

    @abstractmethod
    async def set(self, key: str, value: str, ttl_seconds: int | None = None) -> None:
        pass

    @abstractmethod
    async def delete(self, key: str) -> None:
        pass

    @abstractmethod
    async def increment(self, key: str, ttl_seconds: int | None = None) -> int:
        """Increment a counter; used by sliding-window rate limiters."""
