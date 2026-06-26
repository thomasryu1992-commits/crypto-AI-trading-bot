from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Mapping


@dataclass(frozen=True)
class ReconciliationResult:
    status: str
    venue: str | None
    order_intent_id: str | None
    adapter_order_id: str | None
    reconciled: bool
    mode: str = "shadow"
    block_reasons: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    details: dict[str, Any] = field(default_factory=dict)
    live_order_executed: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class VenueReconciliation:
    """Paper/shadow/live reconciliation interface skeleton.

    Step174 supports paper/shadow simulated reconciliation only. Live
    reconciliation is intentionally not enabled here.
    """

    def reconcile_shadow(self, order_intent: Mapping[str, Any], adapter_result: Mapping[str, Any]) -> ReconciliationResult:
        intent = dict(order_intent or {})
        result = dict(adapter_result or {})
        blocks: list[str] = []
        if not intent:
            blocks.append("ORDER_INTENT_MISSING")
        if not result:
            blocks.append("ADAPTER_RESULT_MISSING")
        if bool(result.get("live_order_executed")):
            blocks.append("LIVE_ORDER_EXECUTION_DETECTED")
        expected_id = str(intent.get("order_intent_id") or "")
        actual_id = str(result.get("order_intent_id") or "")
        if expected_id and actual_id and expected_id != actual_id:
            blocks.append("ORDER_INTENT_ID_MISMATCH")
        ok = not blocks and bool(result.get("accepted")) and bool(result.get("ack_simulated"))
        return ReconciliationResult(
            status="SHADOW_RECONCILED" if ok else "SHADOW_RECONCILIATION_MISMATCH",
            venue=str(result.get("venue") or intent.get("venue") or "") or None,
            order_intent_id=expected_id or actual_id or None,
            adapter_order_id=str(result.get("adapter_order_id") or "") or None,
            reconciled=ok,
            mode="shadow",
            block_reasons=blocks,
            details={"order_intent": intent, "adapter_result": result},
            live_order_executed=False,
        )


def reconcile_shadow_order(order_intent: Mapping[str, Any], adapter_result: Mapping[str, Any]) -> dict[str, Any]:
    return VenueReconciliation().reconcile_shadow(order_intent, adapter_result).to_dict()
