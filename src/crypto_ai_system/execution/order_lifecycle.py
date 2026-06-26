from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Mapping


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


ORDER_LIFECYCLE_STATES = {
    "CREATED",
    "VALIDATED",
    "ROUTED",
    "PAPER_SENT",
    "SHADOW_SENT",
    "LIVE_SENT",
    "ACKED",
    "ACKED_SIMULATED",
    "PARTIALLY_FILLED",
    "FILLED",
    "RECONCILED",
    "CLOSED",
    "FAILED",
    "REJECTED",
    "CANCELLED",
    "TIMEOUT",
    "RECONCILIATION_MISMATCH",
}

TERMINAL_STATES = {"RECONCILED", "CLOSED", "FAILED", "REJECTED", "CANCELLED", "TIMEOUT", "RECONCILIATION_MISMATCH"}

ALLOWED_TRANSITIONS = {
    "CREATED": {"VALIDATED", "REJECTED", "FAILED"},
    "VALIDATED": {"ROUTED", "REJECTED", "FAILED"},
    "ROUTED": {"PAPER_SENT", "SHADOW_SENT", "LIVE_SENT", "REJECTED", "FAILED"},
    "PAPER_SENT": {"ACKED", "ACKED_SIMULATED", "FILLED", "PARTIALLY_FILLED", "REJECTED", "TIMEOUT", "FAILED"},
    "SHADOW_SENT": {"ACKED_SIMULATED", "ACKED", "REJECTED", "TIMEOUT", "FAILED"},
    "LIVE_SENT": {"ACKED", "REJECTED", "TIMEOUT", "FAILED"},
    "ACKED": {"PARTIALLY_FILLED", "FILLED", "CANCELLED", "REJECTED", "TIMEOUT", "FAILED"},
    "ACKED_SIMULATED": {"PARTIALLY_FILLED", "FILLED", "RECONCILED", "CANCELLED", "FAILED"},
    "PARTIALLY_FILLED": {"FILLED", "CANCELLED", "RECONCILED", "FAILED"},
    "FILLED": {"RECONCILED", "CLOSED", "RECONCILIATION_MISMATCH", "FAILED"},
    "RECONCILED": {"CLOSED"},
}


@dataclass(frozen=True)
class LifecycleTransition:
    from_state: str
    to_state: str
    timestamp: str = field(default_factory=utc_now_iso)
    reason: str | None = None
    details: dict[str, Any] = field(default_factory=dict)
    valid: bool = True

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class OrderLifecycle:
    order_intent_id: str
    venue: str | None = None
    mode: str = "shadow"
    state: str = "CREATED"
    created_at: str = field(default_factory=utc_now_iso)
    updated_at: str = field(default_factory=utc_now_iso)
    transitions: list[LifecycleTransition] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    block_reasons: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    live_order_executed: bool = False

    def transition(self, to_state: str, *, reason: str | None = None, details: Mapping[str, Any] | None = None, strict: bool = True) -> "OrderLifecycle":
        to_state = str(to_state).upper()
        if to_state not in ORDER_LIFECYCLE_STATES:
            raise ValueError(f"Unknown lifecycle state: {to_state}")
        allowed = to_state in ALLOWED_TRANSITIONS.get(self.state, set())
        if strict and not allowed:
            raise ValueError(f"Invalid lifecycle transition: {self.state} -> {to_state}")
        transition = LifecycleTransition(
            from_state=self.state,
            to_state=to_state,
            reason=reason,
            details=dict(details or {}),
            valid=allowed,
        )
        self.transitions.append(transition)
        self.state = to_state
        self.updated_at = transition.timestamp
        if not allowed:
            self.warnings.append(f"NON_STANDARD_TRANSITION:{transition.from_state}->{transition.to_state}")
        return self

    def fail(self, state: str = "FAILED", *, reason: str = "UNKNOWN_FAILURE", details: Mapping[str, Any] | None = None) -> "OrderLifecycle":
        self.block_reasons.append(reason)
        return self.transition(state, reason=reason, details=details or {}, strict=False)

    def to_dict(self) -> dict[str, Any]:
        return {
            "order_intent_id": self.order_intent_id,
            "venue": self.venue,
            "mode": self.mode,
            "state": self.state,
            "terminal": self.state in TERMINAL_STATES,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "transitions": [t.to_dict() for t in self.transitions],
            "warnings": list(self.warnings),
            "block_reasons": list(self.block_reasons),
            "metadata": dict(self.metadata),
            "live_order_executed": bool(self.live_order_executed),
        }
