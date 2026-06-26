from __future__ import annotations

from typing import Any, Mapping

from .order_lifecycle import OrderLifecycle


class OrderStateMachine:
    """Small compatibility state machine around OrderLifecycle.

    Step174 keeps this intentionally deterministic and side-effect free. It is
    usable by paper, shadow, and future limited-live lifecycle paths.
    """

    def __init__(self, order_intent: Mapping[str, Any] | None, *, mode: str = "shadow") -> None:
        intent = dict(order_intent or {})
        self.order_intent = intent
        self.lifecycle = OrderLifecycle(
            order_intent_id=str(intent.get("order_intent_id") or intent.get("idempotency_key") or "unknown_order_intent"),
            venue=str(intent.get("venue") or intent.get("preferred_venue") or "unknown"),
            mode=mode,
            metadata={"order_intent": intent},
        )

    def validate(self, *, required: bool = True) -> "OrderStateMachine":
        if required and not self.order_intent:
            self.lifecycle.fail("REJECTED", reason="ORDER_INTENT_MISSING")
            return self
        if required and float(self.order_intent.get("quantity") or 0.0) <= 0:
            self.lifecycle.fail("REJECTED", reason="INVALID_ORDER_QUANTITY")
            return self
        self.lifecycle.transition("VALIDATED", reason="ORDER_INTENT_VALIDATED")
        return self

    def routed(self, venue: str) -> "OrderStateMachine":
        self.lifecycle.venue = venue
        self.lifecycle.transition("ROUTED", reason="VENUE_ROUTED", details={"venue": venue})
        return self

    def shadow_sent(self, payload: Mapping[str, Any]) -> "OrderStateMachine":
        self.lifecycle.transition("SHADOW_SENT", reason="SHADOW_PAYLOAD_BUILT", details={"payload": dict(payload)})
        return self

    def acked_simulated(self, ack: Mapping[str, Any]) -> "OrderStateMachine":
        self.lifecycle.transition("ACKED_SIMULATED", reason="ACK_SIMULATED", details={"ack": dict(ack)})
        return self

    def filled(self, fill: Mapping[str, Any]) -> "OrderStateMachine":
        self.lifecycle.transition("FILLED", reason="SHADOW_FILL_SIMULATED", details={"fill": dict(fill)})
        return self

    def reconciled(self, result: Mapping[str, Any]) -> "OrderStateMachine":
        if bool(result.get("reconciled")):
            self.lifecycle.transition("RECONCILED", reason="RECONCILIATION_OK", details={"reconciliation": dict(result)})
        else:
            self.lifecycle.fail("RECONCILIATION_MISMATCH", reason="RECONCILIATION_MISMATCH", details={"reconciliation": dict(result)})
        return self

    def to_dict(self) -> dict[str, Any]:
        return self.lifecycle.to_dict()
