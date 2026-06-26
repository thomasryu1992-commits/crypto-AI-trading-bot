from __future__ import annotations

from typing import Any, Mapping

from .base_jsonl_store import BaseJsonlStore, event_payload, nested_get


class ExecutionStore(BaseJsonlStore):
    store_name = "execution_store"
    file_name = "execution_store.jsonl"

    def normalize(self, event: Mapping[str, Any]) -> dict[str, Any]:
        p = event_payload(event)
        route = dict(p.get("route_result") or p.get("shadow_result") or {})
        intent = dict(p.get("order_intent") or route.get("order_intent") or {})
        fill = dict(route.get("fill") or route.get("paper_fill") or route.get("shadow_fill") or {})
        return {
            **super().normalize(event),
            "record_id": route.get("route_id") or route.get("shadow_execution_id") or intent.get("order_intent_id") or event.get("event_id"),
            "order_intent_id": intent.get("order_intent_id") or route.get("order_intent_id"),
            "venue": route.get("selected_venue") or route.get("venue") or intent.get("venue"),
            "mode": route.get("mode") or intent.get("mode"),
            "status": route.get("status"),
            "requested_price": intent.get("entry_price") or intent.get("price"),
            "filled_price": fill.get("filled_price") or route.get("filled_price"),
            "fill_ratio": fill.get("fill_ratio") or route.get("fill_ratio"),
            "slippage_bps": route.get("slippage_bps") or fill.get("slippage_bps"),
            "fee": route.get("fee") or fill.get("fee"),
            "funding": route.get("funding"),
            "live_order_executed": bool(route.get("live_order_executed")),
            "network_send_performed": bool(route.get("network_send_performed")),
        }
