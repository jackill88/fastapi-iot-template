import asyncio
from dataclasses import dataclass, field
from time import monotonic

from iot.ports.cache import CachePort


@dataclass
class _CacheEntry:
    value: str
    expires_at: float | None


class InMemoryCacheAdapter(CachePort):
    """Process-local cache for development and single-instance deployments."""

    def __init__(self) -> None:
        self._store: dict[str, _CacheEntry] = {}
        self._lock = asyncio.Lock()

    async def get(self, key: str) -> str | None:
        async with self._lock:
            entry = self._store.get(key)
            if entry is None:
                return None
            if entry.expires_at is not None and monotonic() >= entry.expires_at:
                del self._store[key]
                return None
            return entry.value

    async def set(self, key: str, value: str, ttl_seconds: int | None = None) -> None:
        expires_at = None if ttl_seconds is None else monotonic() + ttl_seconds
        async with self._lock:
            self._store[key] = _CacheEntry(value=value, expires_at=expires_at)

    async def delete(self, key: str) -> None:
        async with self._lock:
            self._store.pop(key, None)

    async def increment(self, key: str, ttl_seconds: int | None = None) -> int:
        async with self._lock:
            entry = self._store.get(key)
            if entry is None or (
                entry.expires_at is not None and monotonic() >= entry.expires_at
            ):
                value = 1
            else:
                value = int(entry.value) + 1
            expires_at = None if ttl_seconds is None else monotonic() + ttl_seconds
            self._store[key] = _CacheEntry(value=str(value), expires_at=expires_at)
            return value
