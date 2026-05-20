import hashlib
import secrets
from dataclasses import dataclass
from uuid import UUID

from iot.domain.models.auth import DeviceAuthContext
from iot.ports.auth import DeviceCredentialPort

_HASH_ITERATIONS = 120_000


@dataclass(frozen=True)
class _StoredCredential:
    tenant_id: str
    salt: str
    key_hash: str


class HmacDeviceCredentialAdapter(DeviceCredentialPort):
    """
    Stores PBKDF2-HMAC-SHA256 hashes of device API keys.

    Plaintext secrets are returned only once from register_key.
    """

    def __init__(self, pepper: str) -> None:
        if not pepper:
            raise ValueError("auth_pepper must be a non-empty secret")
        self._pepper = pepper.encode("utf-8")
        self._credentials: dict[str, _StoredCredential] = {}

    async def authenticate_device(
        self,
        device_id: str,
        secret_key: str,
    ) -> DeviceAuthContext | None:
        stored = self._credentials.get(device_id)
        if stored is None:
            return None
        if not self._verify_secret(secret_key, stored.salt, stored.key_hash):
            return None
        return DeviceAuthContext(
            device_id=UUID(device_id),
            tenant_id=UUID(stored.tenant_id),
        )

    async def register_key(self, device_id: str, tenant_id: str) -> str:
        secret_key = secrets.token_urlsafe(32)
        salt = secrets.token_hex(16)
        key_hash = self._hash_secret(secret_key, salt)
        self._credentials[device_id] = _StoredCredential(
            tenant_id=tenant_id,
            salt=salt,
            key_hash=key_hash,
        )
        return secret_key

    def _hash_secret(self, secret_key: str, salt: str) -> str:
        digest = hashlib.pbkdf2_hmac(
            "sha256",
            secret_key.encode("utf-8"),
            salt.encode("utf-8") + self._pepper,
            _HASH_ITERATIONS,
        )
        return digest.hex()

    def _verify_secret(self, secret_key: str, salt: str, key_hash: str) -> bool:
        candidate = self._hash_secret(secret_key, salt)
        return secrets.compare_digest(candidate, key_hash)
