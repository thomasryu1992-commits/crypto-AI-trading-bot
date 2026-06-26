from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Mapping


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _json_default(value: Any) -> str:
    try:
        return str(value)
    except Exception:
        return "<unserializable>"


def stable_hash(payload: Mapping[str, Any]) -> str:
    raw = json.dumps(dict(payload), sort_keys=True, ensure_ascii=False, default=_json_default)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]


@dataclass(frozen=True)
class EventEnvelope:
    """Common async event envelope for the v5 Hot/Cold Path.

    Hot Path services publish envelopes to an EventBus and do not write directly
    to stores, Telegram, spreadsheets, or feedback engines.
    """

    event_type: str
    payload: dict[str, Any]
    source: str = "hot_path_order_service"
    schema_version: str = "event_envelope_v1"
    event_id: str | None = None
    correlation_id: str | None = None
    timestamp: str = field(default_factory=utc_now_iso)
    priority: str = "normal"
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.event_id is None:
            object.__setattr__(
                self,
                "event_id",
                stable_hash(
                    {
                        "event_type": self.event_type,
                        "payload": self.payload,
                        "source": self.source,
                        "timestamp": self.timestamp,
                        "correlation_id": self.correlation_id,
                    }
                ),
            )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, sort_keys=True, default=_json_default)


REQUIRED_EVENT_FIELDS = {"schema_version", "event_id", "event_type", "timestamp", "source", "payload"}


def ensure_event_envelope(event: EventEnvelope | Mapping[str, Any]) -> EventEnvelope:
    if isinstance(event, EventEnvelope):
        return event
    data = dict(event or {})
    missing = REQUIRED_EVENT_FIELDS - set(data)
    if missing:
        # Build a valid envelope from partial event-like dictionaries.
        return EventEnvelope(
            event_type=str(data.get("event_type") or "unknown.event"),
            payload=dict(data.get("payload") or data),
            source=str(data.get("source") or "unknown"),
            correlation_id=data.get("correlation_id"),
            metadata=dict(data.get("metadata") or {}),
        )
    return EventEnvelope(
        event_type=str(data["event_type"]),
        payload=dict(data.get("payload") or {}),
        source=str(data.get("source") or "unknown"),
        schema_version=str(data.get("schema_version") or "event_envelope_v1"),
        event_id=str(data.get("event_id")) if data.get("event_id") else None,
        correlation_id=str(data.get("correlation_id")) if data.get("correlation_id") else None,
        timestamp=str(data.get("timestamp") or utc_now_iso()),
        priority=str(data.get("priority") or "normal"),
        metadata=dict(data.get("metadata") or {}),
    )
