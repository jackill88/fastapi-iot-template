from iot.config.settings import Settings
from iot.core.container import AppContainer
from iot.domain.models.telemetry import TelemetryIngest, TelemetryRecord
from iot.ports.messaging import MessageBrokerPort


class TelemetryIngestionService:
    """Publishes telemetry to the broker without blocking on persistence."""

    def __init__(
        self,
        broker: MessageBrokerPort,
        settings: Settings,
    ) -> None:
        self._broker = broker
        self._topic = settings.telemetry_topic

    async def ingest(self, payload: TelemetryIngest) -> TelemetryRecord:
        record = TelemetryRecord.model_validate(payload.model_dump())
        await self._broker.publish(self._topic, record.to_broker_payload())
        return record


def build_telemetry_service(
    container: AppContainer,
    settings: Settings,
) -> TelemetryIngestionService | None:
    if container.message_broker is None:
        return None
    return TelemetryIngestionService(container.message_broker, settings)
