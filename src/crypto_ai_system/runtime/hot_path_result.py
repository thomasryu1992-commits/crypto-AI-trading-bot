from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class HotPathResult:
    """Result schema for v5 Hot Path order processing."""

    status: str
    mode: str
    order_intent_id: str | None
    order_intent_allowed: bool
    selected_venue: str | None
    gate_decision: dict[str, Any]
    route_result: dict[str, Any] | None
    parallel_gate_decision: dict[str, Any] | None = None
    event_publish_results: list[dict[str, Any]] = field(default_factory=list)
    latency_ms: float = 0.0
    live_order_executed: bool = False
    block_reasons: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    cold_path_handoff: bool = False
    direct_store_write_performed: bool = False
    direct_report_write_performed: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
