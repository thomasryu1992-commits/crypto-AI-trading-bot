from __future__ import annotations

from typing import Any, Mapping

from crypto_ai_system.auth.auth_health_monitor import evaluate_standx_auth_health

from .exchange_adapter_base import PaperExchangeAdapter


class StandXAdapter(PaperExchangeAdapter):
    venue_name = "standx"

    def __init__(self, market_snapshot: Mapping[str, Any] | None = None) -> None:
        snapshot = dict(market_snapshot or {})
        snapshot.setdefault("venue", "standx")
        snapshot.setdefault("execution_symbol", "BTC-USD")
        snapshot.setdefault("settlement_asset", "DUSD")
        super().__init__(snapshot)

    def place_order(self, order_intent: Mapping[str, Any]) -> dict[str, Any]:
        # Step175 policy: StandXAdapter never refreshes JWT. If auth is required
        # for the requested mode, it only reads token cache data from the market
        # snapshot and fails closed when the token is missing/stale.
        requested_mode = str((order_intent or {}).get("mode") or "paper").lower()
        auth_health = evaluate_standx_auth_health(self.market_snapshot, cfg=self.market_snapshot.get("standx_auth_config") or {}, mode=requested_mode)
        if not auth_health.healthy:
            return self._blocked(order_intent or {}, "STANDX_AUTH_BLOCKED", "StandX order blocked by AuthDaemon/token-cache health gate.")

        # Step171 remains paper-only, but StandX still refuses simulation if DUSD
        # gate data explicitly says the margin venue is unsafe.
        dusd = self.market_snapshot.get("dusd_status")
        if isinstance(dusd, Mapping):
            safe = bool(dusd.get("safe", dusd.get("dusd_safe", True)))
            if not safe:
                return self._blocked(order_intent, "DUSD_RISK", "StandX paper order blocked by DUSD risk gate.")
        elif any(str(k).startswith("dusd_") for k in self.market_snapshot):
            peg_deviation = abs(float(self.market_snapshot.get("dusd_peg_deviation", 0.0) or 0.0))
            liquidity_status = str(self.market_snapshot.get("dusd_liquidity_status") or "ok").lower()
            if peg_deviation > 0.01 or liquidity_status not in {"ok", "healthy", "normal"}:
                return self._blocked(order_intent, "DUSD_RISK", "StandX paper order blocked by DUSD peg/liquidity risk.")
        return super().place_order(order_intent)
