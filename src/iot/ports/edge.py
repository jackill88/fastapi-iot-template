from abc import ABC, abstractmethod

from fastapi import Request

from iot.config.settings import Settings
from iot.domain.models.auth import HumanAuthContext


class EdgeAuthPort(ABC):
    """Parses trusted identity headers injected by an API gateway."""

    @abstractmethod
    def parse_forwarded_identity(
        self,
        request: Request,
        *,
        settings: Settings,
    ) -> HumanAuthContext | None:
        """Return identity if edge headers are present and trusted; else None."""
