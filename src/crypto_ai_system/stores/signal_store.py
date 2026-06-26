from __future__ import annotations

from typing import Any, Mapping

from .base_jsonl_store import BaseJsonlStore, event_payload, nested_get


class SignalStore(BaseJsonlStore):
    store_name = "signal_store"
    file_name = "signal_store.jsonl"

    def normalize(self, event: Mapping[str, Any]) -> dict[str, Any]:
        p = event_payload(event)
        candidate = dict(p.get("entry_candidate") or {})
        return {
            **super().normalize(event),
            "record_id": candidate.get("candidate_id") or event.get("correlation_id") or event.get("event_id"),
            "signal_id": p.get("research_signal_id") or candidate.get("signal_id"),
            "strategy_id": candidate.get("strategy_id") or candidate.get("strategy"),
            "strategy_version": candidate.get("strategy_version"),
            "side": candidate.get("side"),
            "symbol": candidate.get("canonical_symbol") or candidate.get("symbol"),
            "timeframe": candidate.get("timeframe"),
            "entry_price": candidate.get("entry_price"),
            "stop_loss": candidate.get("stop_loss") or candidate.get("sl"),
            "take_profit": candidate.get("take_profit") or candidate.get("tp"),
            "rr": candidate.get("rr") or candidate.get("risk_reward"),
            "mode": p.get("mode") or candidate.get("mode"),
        }
