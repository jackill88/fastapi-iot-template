from typing import Any

from iot.ports.auth import AuthProviderPort


class StubAuthProvider(AuthProviderPort):
    """
    Development-only OAuth stub.

    Accepts a fixed bearer token and returns admin claims. Never enable in production.
    """

    provider_name = "stub"

    def __init__(self, *, accepted_token: str, admin_sub: str = "stub-admin") -> None:
        self._accepted_token = accepted_token
        self._admin_sub = admin_sub

    async def verify_token(self, token: str) -> dict[str, Any]:
        if token != self._accepted_token:
            raise ValueError("Invalid stub OAuth token")
        return {
            "sub": self._admin_sub,
            "email": "admin@example.com",
            "admin": True,
            "scope": "admin",
        }
