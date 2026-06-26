from __future__ import annotations

import hashlib
from dataclasses import asdict, dataclass, field
from typing import Any, Mapping

from crypto_ai_system.auth.auth_health_monitor import evaluate_standx_auth_health

from .exchange_adapter_base import SUPPORTED_EXECUTION_VENUES, normalized_side, to_float, utc_now_iso


@dataclass(frozen=True)
class ShadowOrderResult:
    venue: str
    adapter_mode: str
    order_intent_id: str | None
    client_order_id: str
    adapter_order_id: str
    status: str
    lifecycle_state: str
    accepted: bool
    ack_simulated: bool
    shadow_payload: dict[str, Any]
    requested_quantity: float
    requested_price: float
    side: str
    execution_symbol: str
    live_order_executed: bool = False
    timestamp: str = field(default_factory=utc_now_iso)
    block_reasons: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class ShadowExchangeAdapter:
    """Shadow adapter that builds venue payloads but never sends live orders."""

    adapter_mode = "shadow"

    def __init__(self, venue: str, market_snapshot: Mapping[str, Any] | None = None) -> None:
        venue = str(venue or "").lower()
        if venue not in SUPPORTED_EXECUTION_VENUES:
            raise ValueError(f"Unsupported shadow venue: {venue}")
        self.venue_name = venue
        self.market_snapshot = dict(market_snapshot or {})

    def build_shadow_payload(self, order_intent: Mapping[str, Any]) -> dict[str, Any]:
        intent = dict(order_intent or {})
        symbol = str(intent.get("execution_symbol") or intent.get("canonical_symbol") or self.market_snapshot.get("execution_symbol") or "BTC-PERP")
        side = normalized_side(intent.get("side"))
        payload = {
            "venue": self.venue_name,
            "adapter_mode": "shadow",
            "execution_symbol": symbol,
            "side": side,
            "order_type": str(intent.get("order_type") or "market").lower(),
            "quantity": to_float(intent.get("quantity"), 0.0),
            "price": to_float(intent.get("entry_price"), 0.0),
            "stop_loss": intent.get("stop_loss"),
            "take_profit": intent.get("take_profit"),
            "client_order_id": str(intent.get("idempotency_key") or intent.get("client_order_id") or ""),
            "reduce_only": bool(intent.get("reduce_only", False)),
            "post_only": bool(intent.get("post_only", False)),
            "signing_required": self.venue_name in {"extended", "standx"},
            "signing_performed": False,
            "network_send_performed": False,
            "live_order_executed": False,
        }
        if self.venue_name == "standx":
            payload["settlement_asset"] = "DUSD"
            payload["requires_standx_auth_daemon"] = True
        elif self.venue_name == "hyperliquid":
            payload["settlement_asset"] = "USDC"
            payload["payload_family"] = "hyperliquid_order_wire_format_shadow"
        else:
            payload["settlement_asset"] = "USDC"
            payload["payload_family"] = "extended_order_payload_shadow"
        return payload

    def send_shadow_order(self, order_intent: Mapping[str, Any]) -> dict[str, Any]:
        intent = dict(order_intent or {})
        if bool(intent.get("live_order_requested") or intent.get("live_order_executed")):
            return self._blocked(intent, "LIVE_ORDER_BLOCKED_IN_SHADOW_ADAPTER")
        if self.venue_name == "standx":
            auth_health = evaluate_standx_auth_health(self.market_snapshot, cfg=self.market_snapshot.get("standx_auth_config") or {}, mode="shadow")
            if not auth_health.healthy:
                return self._blocked(intent, "STANDX_AUTH_BLOCKED")
        side = normalized_side(intent.get("side"))
        qty = to_float(intent.get("quantity"), 0.0)
        price = to_float(intent.get("entry_price"), 0.0)
        if side == "UNKNOWN":
            return self._blocked(intent, "INVALID_ORDER_SIDE")
        if qty <= 0:
            return self._blocked(intent, "INVALID_ORDER_QUANTITY")
        payload = self.build_shadow_payload(intent)
        seed = f"shadow|{self.venue_name}|{intent.get('order_intent_id')}|{payload.get('client_order_id')}|{qty}|{price}"
        adapter_order_id = f"shadow_{self.venue_name}_{hashlib.sha1(seed.encode('utf-8')).hexdigest()[:16]}"
        return ShadowOrderResult(
            venue=self.venue_name,
            adapter_mode="shadow",
            order_intent_id=str(intent.get("order_intent_id")) if intent.get("order_intent_id") else None,
            client_order_id=str(payload.get("client_order_id") or adapter_order_id),
            adapter_order_id=adapter_order_id,
            status="SHADOW_ACKED_SIMULATED",
            lifecycle_state="ACKED_SIMULATED",
            accepted=True,
            ack_simulated=True,
            shadow_payload=payload,
            requested_quantity=qty,
            requested_price=price,
            side=side,
            execution_symbol=str(payload.get("execution_symbol")),
            live_order_executed=False,
            warnings=["SHADOW_PAYLOAD_ONLY", "NO_NETWORK_SEND", "ACK_SIMULATED"],
            raw={"order_intent": intent, "venue_snapshot": self.market_snapshot},
        ).to_dict()

    def _blocked(self, intent: Mapping[str, Any], code: str) -> dict[str, Any]:
        payload = self.build_shadow_payload(intent) if intent else {"venue": self.venue_name, "live_order_executed": False}
        return ShadowOrderResult(
            venue=self.venue_name,
            adapter_mode="shadow",
            order_intent_id=str(intent.get("order_intent_id")) if intent.get("order_intent_id") else None,
            client_order_id=str(intent.get("idempotency_key") or ""),
            adapter_order_id=f"shadow_blocked_{self.venue_name}_{hashlib.sha1((str(intent)+code).encode('utf-8')).hexdigest()[:12]}",
            status="SHADOW_REJECTED",
            lifecycle_state="REJECTED",
            accepted=False,
            ack_simulated=False,
            shadow_payload=payload,
            requested_quantity=to_float(intent.get("quantity"), 0.0),
            requested_price=to_float(intent.get("entry_price"), 0.0),
            side=normalized_side(intent.get("side")),
            execution_symbol=str(intent.get("execution_symbol") or intent.get("canonical_symbol") or ""),
            live_order_executed=False,
            block_reasons=[code],
            raw={"order_intent": dict(intent)},
        ).to_dict()
