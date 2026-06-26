from __future__ import annotations

from typing import Any, Mapping

from .exchange_adapter_base import PaperExchangeAdapter


class HyperliquidAdapter(PaperExchangeAdapter):
    venue_name = "hyperliquid"

    def __init__(self, market_snapshot: Mapping[str, Any] | None = None) -> None:
        snapshot = dict(market_snapshot or {})
        snapshot.setdefault("venue", "hyperliquid")
        snapshot.setdefault("execution_symbol", "BTC")
        snapshot.setdefault("settlement_asset", "USDC")
        super().__init__(snapshot)
