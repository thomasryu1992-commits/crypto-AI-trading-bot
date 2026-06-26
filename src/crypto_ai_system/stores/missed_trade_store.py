from __future__ import annotations

from typing import Any, Mapping

from .base_jsonl_store import BaseJsonlStore, event_payload, nested_get


class MissedTradeStore(BaseJsonlStore):
    store_name = "missed_trade_store"
    file_name = "missed_trade_store.jsonl"

    def normalize(self, event: Mapping[str, Any]) -> dict[str, Any]:
        p = event_payload(event)
        candidate = dict(p.get("entry_candidate") or {})
        gate = dict(p.get("gate_decision") or p.get("parallel_gate_decision") or {})
        return {
            **super().normalize(event),
            "record_id": candidate.get("candidate_id") or event.get("event_id"),
            "signal_id": candidate.get("signal_id"),
            "strategy_id": candidate.get("strategy_id") or candidate.get("strategy"),
            "strategy_version": candidate.get("strategy_version"),
            "side": candidate.get("side"),
            "symbol": candidate.get("canonical_symbol") or candidate.get("symbol"),
            "decision_type": p.get("decision_type") or "MISSED_TRADE",
            "blocked_reason": p.get("blocked_reason") or gate.get("status"),
            "block_reasons": gate.get("block_reasons") or p.get("block_reasons") or [],
            "hypothetical_r": p.get("hypothetical_r"),
            "would_hit_tp": p.get("would_hit_tp"),
            "would_hit_sl": p.get("would_hit_sl"),
            "false_block": p.get("false_block"),
        }
