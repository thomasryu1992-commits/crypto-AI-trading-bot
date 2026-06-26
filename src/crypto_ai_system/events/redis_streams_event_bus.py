from __future__ import annotations

from typing import Any, Mapping

from .event_bus import EventBus, EventBusHealth, EventPublishResult
from .event_envelope import EventEnvelope, ensure_event_envelope


class RedisStreamsEventBus(EventBus):
    """Redis Streams interface stub for future production cutover.

    Step172 keeps local_jsonl as the active backend. This class exists so config
    and call sites can target Redis later without changing the Hot Path API.
    """

    backend = "redis_streams"

    def __init__(self, stream_name: str = "crypto_ai_events", enabled: bool = False) -> None:
        self.stream_name = stream_name
        self.enabled = bool(enabled)

    def publish(self, event: EventEnvelope | Mapping[str, Any]) -> EventPublishResult:
        envelope = ensure_event_envelope(event)
        if not self.enabled:
            return EventPublishResult(
                ok=False,
                backend=self.backend,
                event_id=envelope.event_id,
                event_type=envelope.event_type,
                status="REDIS_STREAMS_DISABLED",
                error="Redis Streams backend is not enabled in Step172.",
                metadata={"stream_name": self.stream_name},
            )
        return EventPublishResult(
            ok=False,
            backend=self.backend,
            event_id=envelope.event_id,
            event_type=envelope.event_type,
            status="REDIS_STREAMS_NOT_IMPLEMENTED_IN_STEP172",
            error="Use LocalJsonlEventBus until Redis client wiring is added.",
            metadata={"stream_name": self.stream_name},
        )

    def flush(self) -> EventPublishResult:
        return EventPublishResult(ok=True, backend=self.backend, event_id=None, event_type=None, status="FLUSH_NOOP")

    def health_check(self) -> EventBusHealth:
        return EventBusHealth(ok=False, backend=self.backend, writable=False, status="DISABLED", metadata={"stream_name": self.stream_name})
