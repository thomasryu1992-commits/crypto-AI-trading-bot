from __future__ import annotations

import hashlib
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Mapping

SUPPORTED_EXECUTION_VENUES = {"extended", "hyperliquid", "standx"}
PAPER_ONLY_BLOCK_REASON = "STEP171_PAPER_ONLY_NO_LIVE_EXECUTION"


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def to_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        return float(value)
    except Exception:
        return default


def normalized_side(value: Any) -> str:
    text = str(value or "").upper()
    if text in {"BUY", "LONG"}:
        return "BUY"
    if text in {"SELL", "SHORT"}:
        return "SELL"
    return "UNKNOWN"


@dataclass(frozen=True)
class AdapterError:
    venue: str
    code: str
    message: str
    retryable: bool = False
    raw: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class AdapterOrderResult:
    venue: str
    adapter_mode: str
    order_intent_id: str | None
    client_order_id: str
    adapter_order_id: str
    status: str
    lifecycle_state: str
    accepted: bool
    filled: bool
    filled_quantity: float
    filled_price: float
    requested_quantity: float
    requested_price: float
    side: str
    execution_symbol: str
    fee: float = 0.0
    slippage_bps: float = 0.0
    live_order_executed: bool = False
    timestamp: str = field(default_factory=utc_now_iso)
    block_reasons: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class AdapterPosition:
    venue: str
    execution_symbol: str
    quantity: float = 0.0
    side: str = "FLAT"
    entry_price: float = 0.0
    unrealized_pnl: float = 0.0
    timestamp: str = field(default_factory=utc_now_iso)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class ExchangeAdapter(ABC):
    """v4 execution adapter interface.

    Step171 implements paper adapters only. The interface is already shaped so
    paper, shadow, and future limited-live paths can consume the same
    OrderIntent schema without changing the caller.
    """

    venue_name: str = "base"
    live_allowed: bool = False
    adapter_mode: str = "paper"

    def __init__(self, market_snapshot: Mapping[str, Any] | None = None) -> None:
        self.market_snapshot = dict(market_snapshot or {})
        self._orders: dict[str, dict[str, Any]] = {}

    @abstractmethod
    def get_market_snapshot(self, symbol: str) -> dict[str, Any]: ...

    @abstractmethod
    def get_orderbook(self, symbol: str, depth: int = 20) -> dict[str, Any]: ...

    @abstractmethod
    def get_funding(self, symbol: str) -> dict[str, Any]: ...

    @abstractmethod
    def get_position(self, symbol: str) -> dict[str, Any]: ...

    @abstractmethod
    def get_open_orders(self, symbol: str) -> list[dict[str, Any]]: ...

    @abstractmethod
    def place_order(self, order_intent: Mapping[str, Any]) -> dict[str, Any]: ...

    @abstractmethod
    def cancel_order(self, order_id: str) -> dict[str, Any]: ...

    @abstractmethod
    def reduce_position(self, symbol: str, qty: float) -> dict[str, Any]: ...

    @abstractmethod
    def close_position(self, symbol: str) -> dict[str, Any]: ...

    @abstractmethod
    def reconcile(self, order_id: str, position_id: str | None = None) -> dict[str, Any]: ...


class PaperExchangeAdapter(ExchangeAdapter):
    """Safe paper-only adapter base for Step171.

    No network requests and no live orders are performed here. place_order()
    simulates ACK + fill against the provided venue market snapshot.
    """

    live_allowed = False
    adapter_mode = "paper"

    def get_market_snapshot(self, symbol: str) -> dict[str, Any]:
        snapshot = dict(self.market_snapshot)
        snapshot.setdefault("venue", self.venue_name)
        snapshot.setdefault("canonical_symbol", symbol)
        snapshot.setdefault("execution_symbol", snapshot.get("market") or symbol)
        snapshot.setdefault("adapter_mode", self.adapter_mode)
        snapshot.setdefault("live_allowed", False)
        return snapshot

    def get_orderbook(self, symbol: str, depth: int = 20) -> dict[str, Any]:
        snap = self.get_market_snapshot(symbol)
        mid = to_float(snap.get("mid_price") or snap.get("mark_price") or snap.get("index_price"), 0.0)
        spread_bps = to_float(snap.get("spread_bps"), 0.0)
        half_spread = mid * spread_bps / 10000.0 / 2.0 if mid > 0 else 0.0
        bid = to_float(snap.get("bid_price"), mid - half_spread if mid else 0.0)
        ask = to_float(snap.get("ask_price"), mid + half_spread if mid else 0.0)
        return {
            "venue": self.venue_name,
            "symbol": symbol,
            "depth": depth,
            "bid_price": bid,
            "ask_price": ask,
            "bid_depth_notional": to_float(snap.get("bid_depth_notional") or snap.get("orderbook_bid_depth"), 0.0),
            "ask_depth_notional": to_float(snap.get("ask_depth_notional") or snap.get("orderbook_ask_depth"), 0.0),
            "live_order_executed": False,
        }

    def get_funding(self, symbol: str) -> dict[str, Any]:
        snap = self.get_market_snapshot(symbol)
        return {"venue": self.venue_name, "symbol": symbol, "funding_rate": to_float(snap.get("funding_rate"), 0.0), "live_order_executed": False}

    def get_position(self, symbol: str) -> dict[str, Any]:
        return AdapterPosition(venue=self.venue_name, execution_symbol=symbol).to_dict()

    def get_open_orders(self, symbol: str) -> list[dict[str, Any]]:
        return [o for o in self._orders.values() if o.get("execution_symbol") == symbol and o.get("status") in {"PAPER_ACKED", "PAPER_PARTIALLY_FILLED"}]

    def place_order(self, order_intent: Mapping[str, Any]) -> dict[str, Any]:
        intent = dict(order_intent or {})
        requested_mode = str(intent.get("mode") or "paper").lower()
        if requested_mode not in {"paper", "paper_forward"}:
            return self._blocked(intent, "NON_PAPER_MODE_REJECTED", f"Step171 adapters accept paper mode only, got {requested_mode}.")
        if bool(intent.get("live_order_requested") or intent.get("live_order_executed")):
            return self._blocked(intent, PAPER_ONLY_BLOCK_REASON, "Live order execution is blocked in Step171.")
        if str(intent.get("status") or "").upper() not in {"CREATED", "ORDER_INTENT_READY", "VALIDATED"}:
            return self._blocked(intent, "ORDER_INTENT_NOT_CREATED", "OrderIntent must be created/validated before paper adapter routing.")
        side = normalized_side(intent.get("side"))
        if side == "UNKNOWN":
            return self._blocked(intent, "INVALID_ORDER_SIDE", "OrderIntent side must be LONG/SHORT or BUY/SELL.")
        qty = to_float(intent.get("quantity") or intent.get("qty"), 0.0)
        if qty <= 0:
            return self._blocked(intent, "INVALID_ORDER_QUANTITY", "OrderIntent quantity must be positive.")
        symbol = str(intent.get("execution_symbol") or intent.get("canonical_symbol") or "BTC-PERP")
        requested_price = to_float(intent.get("entry_price") or intent.get("price"), 0.0)
        fill_price = self._paper_fill_price(side, requested_price)
        order_id_seed = f"{self.venue_name}|{intent.get('order_intent_id')}|{intent.get('idempotency_key')}|{fill_price}|{qty}"
        adapter_order_id = f"paper_{self.venue_name}_{hashlib.sha1(order_id_seed.encode('utf-8')).hexdigest()[:16]}"
        client_order_id = str(intent.get("idempotency_key") or intent.get("client_order_id") or adapter_order_id)
        slippage_bps = self._slippage_bps(requested_price, fill_price, side)
        result = AdapterOrderResult(
            venue=self.venue_name,
            adapter_mode=self.adapter_mode,
            order_intent_id=str(intent.get("order_intent_id")) if intent.get("order_intent_id") else None,
            client_order_id=client_order_id,
            adapter_order_id=adapter_order_id,
            status="PAPER_FILLED",
            lifecycle_state="FILLED",
            accepted=True,
            filled=True,
            filled_quantity=qty,
            filled_price=fill_price,
            requested_quantity=qty,
            requested_price=requested_price,
            side=side,
            execution_symbol=symbol,
            slippage_bps=slippage_bps,
            live_order_executed=False,
            warnings=["PAPER_SIMULATED_FILL"],
            raw={"order_intent": intent, "venue_snapshot": self.get_market_snapshot(symbol)},
        ).to_dict()
        self._orders[adapter_order_id] = result
        return result

    def cancel_order(self, order_id: str) -> dict[str, Any]:
        order = self._orders.get(str(order_id))
        if not order:
            return {"venue": self.venue_name, "adapter_mode": self.adapter_mode, "status": "PAPER_CANCEL_NOT_FOUND", "order_id": order_id, "live_order_executed": False}
        order = dict(order)
        order["status"] = "PAPER_CANCELLED"
        order["lifecycle_state"] = "CANCELLED"
        self._orders[str(order_id)] = order
        return order

    def reduce_position(self, symbol: str, qty: float) -> dict[str, Any]:
        return {"venue": self.venue_name, "symbol": symbol, "qty": float(qty), "status": "PAPER_REDUCE_POSITION_SIMULATED", "live_order_executed": False}

    def close_position(self, symbol: str) -> dict[str, Any]:
        return {"venue": self.venue_name, "symbol": symbol, "status": "PAPER_CLOSE_POSITION_SIMULATED", "live_order_executed": False}

    def reconcile(self, order_id: str, position_id: str | None = None) -> dict[str, Any]:
        order = self._orders.get(str(order_id), {})
        ok = bool(order) and bool(order.get("filled")) and not bool(order.get("live_order_executed"))
        return {
            "venue": self.venue_name,
            "adapter_mode": self.adapter_mode,
            "order_id": order_id,
            "position_id": position_id,
            "reconciled": ok,
            "status": "PAPER_RECONCILED" if ok else "PAPER_RECONCILIATION_NOT_FOUND",
            "live_order_executed": False,
            "order": order,
        }

    def _paper_fill_price(self, side: str, requested_price: float) -> float:
        snap = self.get_market_snapshot(str(self.market_snapshot.get("canonical_symbol") or "BTC-PERP"))
        bid = to_float(snap.get("bid_price"), 0.0)
        ask = to_float(snap.get("ask_price"), 0.0)
        mid = to_float(snap.get("mid_price") or snap.get("mark_price") or snap.get("index_price"), requested_price)
        if side == "BUY" and ask > 0:
            return ask
        if side == "SELL" and bid > 0:
            return bid
        return mid if mid > 0 else requested_price

    def _slippage_bps(self, requested_price: float, filled_price: float, side: str) -> float:
        if requested_price <= 0 or filled_price <= 0:
            return 0.0
        raw = (filled_price - requested_price) / requested_price * 10000.0
        return raw if side == "BUY" else -raw

    def _blocked(self, intent: Mapping[str, Any], code: str, message: str) -> dict[str, Any]:
        return AdapterOrderResult(
            venue=self.venue_name,
            adapter_mode=self.adapter_mode,
            order_intent_id=str(intent.get("order_intent_id")) if intent.get("order_intent_id") else None,
            client_order_id=str(intent.get("idempotency_key") or ""),
            adapter_order_id=f"blocked_{self.venue_name}_{hashlib.sha1((str(intent) + code).encode('utf-8')).hexdigest()[:12]}",
            status="PAPER_REJECTED",
            lifecycle_state="REJECTED",
            accepted=False,
            filled=False,
            filled_quantity=0.0,
            filled_price=0.0,
            requested_quantity=to_float(intent.get("quantity"), 0.0),
            requested_price=to_float(intent.get("entry_price"), 0.0),
            side=normalized_side(intent.get("side")),
            execution_symbol=str(intent.get("execution_symbol") or intent.get("canonical_symbol") or ""),
            live_order_executed=False,
            block_reasons=[code],
            raw={"message": message, "order_intent": dict(intent)},
        ).to_dict()
