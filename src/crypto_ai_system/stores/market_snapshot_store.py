from __future__ import annotations

from typing import Any, Mapping

from .base_jsonl_store import BaseJsonlStore, event_payload


class MarketSnapshotStore(BaseJsonlStore):
    store_name = "market_snapshot_store"
    file_name = "market_snapshot_store.jsonl"

    def normalize(self, event: Mapping[str, Any]) -> dict[str, Any]:
        p = event_payload(event)
        return {
            **super().normalize(event),
            "record_id": p.get("snapshot_id") or event.get("event_id"),
            "symbol": p.get("symbol"),
            "timeframe": p.get("timeframe"),
            "venue_prices": p.get("venue_prices"),
            "spread_bps": p.get("spread_bps"),
            "depth": p.get("depth"),
            "funding": p.get("funding"),
            "open_interest": p.get("open_interest") or p.get("oi"),
            "cvd": p.get("cvd"),
            "regime": p.get("regime"),
        }
