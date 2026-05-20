from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable
from typing import Any

MessageHandler = Callable[[dict[str, Any]], Awaitable[None]]


class MessageBrokerPort(ABC):
    """Decouples API ingestion from persistence and data-lake workers."""

    @abstractmethod
    async def publish(self, topic: str, payload: dict[str, Any]) -> bool:
        """Publish a payload to a topic or stream."""

    @abstractmethod
    async def subscribe(
        self,
        topic: str,
        consumer_group: str,
        callback: MessageHandler,
    ) -> None:
        """Listen to a stream/queue and invoke callback for each message."""
