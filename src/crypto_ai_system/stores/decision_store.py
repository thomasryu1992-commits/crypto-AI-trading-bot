from __future__ import annotations

from typing import Any, Mapping

from .base_jsonl_store import BaseJsonlStore, event_payload, nested_get


DECISION_TYPES = {
    "EXECUTED",
    "BLOCKED_BY_DATA",
    "BLOCKED_BY_RESEARCH_SIGNAL",
    "BLOCKED_BY_LIQUIDITY",
    "BLOCKED_BY_VENUE_DISAGREEMENT",
    "BLOCKED_BY_RISK",
    "REDUCED_SIZE",
    "SKIPPED_DUPLICATE_SIGNAL",
    "SKIPPED_OPEN_POSITION",
    "EXECUTION_FAILED",
    "BLOCKED_BY_PARALLEL_GATE",
    "BLOCKED_BY_PRODUCTION_ENTRY_GATE",
}


def classify_decision(event_type: str, payload: Mapping[str, Any]) -> str:
    reasons = [str(x) for x in (payload.get("block_reasons") or [])]
    status = str(payload.get("status") or "")
    risk_level = str(payload.get("risk_level") or nested_get(payload, "trade_permission", "risk_level", default=""))
    if event_type == "decision.parallel_gate_runner" and not bool(payload.get("passed", True)):
        return "BLOCKED_BY_PARALLEL_GATE"
    if event_type == "decision.hot_path_blocked":
        return "BLOCKED_BY_DATA"
    if not bool(payload.get("order_intent_allowed", True)):
        joined = "|".join(reasons + [status])
        if any(k in joined for k in ["SOURCE", "FALLBACK", "SAMPLE", "STALE", "DATA"]):
            return "BLOCKED_BY_DATA"
        if any(k in joined for k in ["RESEARCH", "ALLOW_LONG", "ALLOW_SHORT", "RISK_LEVEL_BLOCKED"]):
            return "BLOCKED_BY_RESEARCH_SIGNAL"
        if any(k in joined for k in ["LIQUIDITY", "SPREAD", "DEPTH", "SLIPPAGE"]):
            return "BLOCKED_BY_LIQUIDITY"
        if any(k in joined for k in ["DIVERGENCE", "CONSENSUS", "VENUE"]):
            return "BLOCKED_BY_VENUE_DISAGREEMENT"
        if any(k in joined for k in ["RISK", "LOSS", "LEVERAGE"]):
            return "BLOCKED_BY_RISK"
        return "BLOCKED_BY_PRODUCTION_ENTRY_GATE"
    if risk_level == "reduced" or payload.get("position_size_multiplier") in (0.5, "0.5"):
        return "REDUCED_SIZE"
    return "EXECUTED"


class DecisionStore(BaseJsonlStore):
    store_name = "decision_store"
    file_name = "decision_store.jsonl"

    def normalize(self, event: Mapping[str, Any]) -> dict[str, Any]:
        p = event_payload(event)
        event_type = str(event.get("event_type") or "")
        decision_type = str(p.get("decision_type") or classify_decision(event_type, p))
        return {
            **super().normalize(event),
            "record_id": p.get("decision_id") or p.get("order_intent_id") or event.get("event_id"),
            "decision_type": decision_type,
            "gate_status": p.get("status"),
            "passed": p.get("passed"),
            "order_intent_allowed": p.get("order_intent_allowed"),
            "selected_venue": p.get("selected_venue") or p.get("preferred_venue"),
            "risk_level": p.get("risk_level") or nested_get(p, "trade_permission", "risk_level"),
            "block_reasons": p.get("block_reasons") or [],
            "gate_results": p.get("gate_results") or p.get("parallel_gate_results") or p.get("details"),
        }
