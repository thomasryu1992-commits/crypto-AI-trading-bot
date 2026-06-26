from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field
from typing import Any, Mapping

from .event_envelope import EventEnvelope


@dataclass(frozen=True)
class EventPublishResult:
    ok: bool
    backend: str
    event_id: str | None
    event_type: str | None
    status: str
    latency_ms: float = 0.0
    path: str | None = None
    error: str | None = None
    dead_lettered: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class EventBusHealth:
    ok: bool
    backend: str
    writable: bool
    path: str | None = None
    status: str = "UNKNOWN"
    error: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class EventBus(ABC):
    """Event bus interface for v5 async Cold Path handoff."""

    backend: str = "base"

    @abstractmethod
    def publish(self, event: EventEnvelope | Mapping[str, Any]) -> EventPublishResult: ...

    @abstractmethod
    def flush(self) -> EventPublishResult: ...

    @abstractmethod
    def health_check(self) -> EventBusHealth: ...
