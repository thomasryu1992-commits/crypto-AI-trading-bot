from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Mapping

from .dead_letter_queue import DeadLetterQueue
from .event_bus import EventBus, EventBusHealth, EventPublishResult
from .event_envelope import EventEnvelope, ensure_event_envelope


class LocalJsonlEventBus(EventBus):
    """Development event bus using JSONL append.

    This is the safe default for Step172. It gives the Hot Path a fast append-only
    queue and lets Cold Path workers consume events later.
    """

    backend = "local_jsonl"

    def __init__(
        self,
        path: str | Path = "data/events/hot_path_events.jsonl",
        dead_letter_path: str | Path = "data/events/dead_letter.jsonl",
        publish_timeout_ms: float = 20.0,
    ) -> None:
        self.path = Path(path)
        self.publish_timeout_ms = float(publish_timeout_ms)
        self.dead_letters = DeadLetterQueue(dead_letter_path)

    def publish(self, event: EventEnvelope | Mapping[str, Any]) -> EventPublishResult:
        started = time.perf_counter()
        try:
            envelope = ensure_event_envelope(event)
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as fh:
                fh.write(envelope.to_json() + "\n")
            latency_ms = (time.perf_counter() - started) * 1000.0
            status = "PUBLISHED" if latency_ms <= self.publish_timeout_ms else "PUBLISHED_SLOW"
            return EventPublishResult(
                ok=True,
                backend=self.backend,
                event_id=envelope.event_id,
                event_type=envelope.event_type,
                status=status,
                latency_ms=round(latency_ms, 6),
                path=str(self.path),
                metadata={"timeout_ms": self.publish_timeout_ms},
            )
        except Exception as exc:
            latency_ms = (time.perf_counter() - started) * 1000.0
            raw = event.to_dict() if hasattr(event, "to_dict") else dict(event or {})
            dlq_record = self.dead_letters.append(event=raw, reason="event_publish_failed", error=str(exc))
            return EventPublishResult(
                ok=False,
                backend=self.backend,
                event_id=raw.get("event_id"),
                event_type=raw.get("event_type"),
                status="PUBLISH_FAILED_DEAD_LETTERED",
                latency_ms=round(latency_ms, 6),
                path=str(self.path),
                error=str(exc),
                dead_lettered=True,
                metadata={"dead_letter_path": str(self.dead_letters.path), "dead_letter_timestamp": dlq_record.timestamp},
            )

    def flush(self) -> EventPublishResult:
        return EventPublishResult(ok=True, backend=self.backend, event_id=None, event_type=None, status="FLUSH_NOOP", path=str(self.path))

    def health_check(self) -> EventBusHealth:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            probe = self.path.parent / ".event_bus_probe"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink(missing_ok=True)
            return EventBusHealth(ok=True, backend=self.backend, writable=True, path=str(self.path), status="HEALTHY")
        except Exception as exc:
            return EventBusHealth(ok=False, backend=self.backend, writable=False, path=str(self.path), status="UNHEALTHY", error=str(exc))
