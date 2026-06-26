from __future__ import annotations

from typing import Any, Mapping

from .base_jsonl_store import BaseJsonlStore, event_payload


class OutcomeStore(BaseJsonlStore):
    store_name = "outcome_store"
    file_name = "outcome_store.jsonl"

    def normalize(self, event: Mapping[str, Any]) -> dict[str, Any]:
        p = event_payload(event)
        return {
            **super().normalize(event),
            "record_id": p.get("outcome_id") or p.get("order_intent_id") or event.get("event_id"),
            "order_intent_id": p.get("order_intent_id"),
            "strategy_id": p.get("strategy_id"),
            "strategy_version": p.get("strategy_version"),
            "exit_reason": p.get("exit_reason"),
            "gross_r": p.get("gross_r"),
            "net_r": p.get("net_r"),
            "mfe": p.get("mfe"),
            "mae": p.get("mae"),
            "holding_hours": p.get("holding_hours"),
            "timeout": p.get("timeout"),
            "tp_hit": p.get("tp_hit"),
            "sl_hit": p.get("sl_hit"),
        }
