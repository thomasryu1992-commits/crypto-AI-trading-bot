from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Mapping

from .dusd_status_schema import DUSDStatus, evaluate_dusd_status


def _parse_ts(value: Any) -> datetime:
    if isinstance(value, datetime):
        return value.astimezone(timezone.utc) if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if value in {None, ""}:
        return datetime.now(timezone.utc)
    text = str(value).replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(text)
        return dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        return datetime.now(timezone.utc)


def _to_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        return float(value)
    except Exception:
        return default


@dataclass(frozen=True)
class OrderbookDepth:
    bid_depth_notional: float = 0.0
    ask_depth_notional: float = 0.0
    depth_notional: float = 0.0
    depth_levels: int = 20

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class VenueMarketSnapshot:
    timestamp: datetime
    venue: str
    canonical_symbol: str
    execution_symbol: str
    data_source: str
    mark_price: float
    index_price: float
    mid_price: float
    bid_price: float
    ask_price: float
    spread_bps: float
    funding_rate: float | None = None
    orderbook_depth: OrderbookDepth = field(default_factory=OrderbookDepth)
    source_freshness_sec: float = 0.0
    websocket_lag_sec: float = 0.0
    last_trade_age_sec: float = 0.0
    orderbook_age_sec: float = 0.0
    venue_live_allowed: bool = False
    is_fallback: bool = False
    is_sample: bool = False
    is_synthetic: bool = False
    dusd_status: DUSDStatus | None = None
    raw: dict[str, Any] = field(default_factory=dict)

    @property
    def depth_notional(self) -> float:
        return self.orderbook_depth.depth_notional

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["timestamp"] = self.timestamp.isoformat()
        if self.dusd_status is not None:
            data["dusd_status"] = self.dusd_status.to_dict()
        return data


def _spread_bps(bid: float, ask: float, mid: float) -> float:
    if mid <= 0 or ask <= 0 or bid <= 0:
        return 0.0
    return ((ask - bid) / mid) * 10000.0


def normalize_venue_snapshot(payload: Mapping[str, Any] | None) -> VenueMarketSnapshot:
    raw = dict(payload or {})
    venue = str(raw.get("venue") or raw.get("exchange") or "unknown").lower()
    canonical_symbol = str(raw.get("canonical_symbol") or raw.get("symbol") or "BTC-PERP").upper()
    execution_symbol = str(raw.get("execution_symbol") or raw.get("market") or raw.get("exchange_symbol") or canonical_symbol)
    data_source = str(raw.get("data_source") or raw.get("source") or venue)

    bid = _to_float(raw.get("bid_price") or raw.get("bid"), 0.0)
    ask = _to_float(raw.get("ask_price") or raw.get("ask"), 0.0)
    mid = _to_float(raw.get("mid_price") or raw.get("mid"), 0.0)
    if mid <= 0 and bid > 0 and ask > 0:
        mid = (bid + ask) / 2.0
    mark = _to_float(raw.get("mark_price") or raw.get("mark") or mid, mid)
    index = _to_float(raw.get("index_price") or raw.get("index") or mark, mark)
    spread = _to_float(raw.get("spread_bps"), _spread_bps(bid, ask, mid))

    bid_depth = _to_float(raw.get("bid_depth_notional") or raw.get("orderbook_bid_depth"), 0.0)
    ask_depth = _to_float(raw.get("ask_depth_notional") or raw.get("orderbook_ask_depth"), 0.0)
    depth = _to_float(raw.get("depth_notional"), bid_depth + ask_depth)
    depth_levels = int(_to_float(raw.get("depth_levels"), 20))

    dusd = None
    if venue == "standx" or "dusd_status" in raw or any(str(k).startswith("dusd_") for k in raw):
        dusd_payload = raw.get("dusd_status") if isinstance(raw.get("dusd_status"), Mapping) else raw
        dusd = evaluate_dusd_status(dusd_payload)

    return VenueMarketSnapshot(
        timestamp=_parse_ts(raw.get("timestamp") or raw.get("ts")),
        venue=venue,
        canonical_symbol=canonical_symbol,
        execution_symbol=execution_symbol,
        data_source=data_source,
        mark_price=mark,
        index_price=index,
        mid_price=mid,
        bid_price=bid,
        ask_price=ask,
        spread_bps=spread,
        funding_rate=None if raw.get("funding_rate") is None else _to_float(raw.get("funding_rate"), 0.0),
        orderbook_depth=OrderbookDepth(bid_depth, ask_depth, depth, depth_levels),
        source_freshness_sec=_to_float(raw.get("source_freshness_sec"), 0.0),
        websocket_lag_sec=_to_float(raw.get("websocket_lag_sec"), 0.0),
        last_trade_age_sec=_to_float(raw.get("last_trade_age_sec"), 0.0),
        orderbook_age_sec=_to_float(raw.get("orderbook_age_sec"), 0.0),
        venue_live_allowed=bool(raw.get("venue_live_allowed", False)),
        is_fallback=bool(raw.get("is_fallback") or str(data_source).lower().startswith("fallback")),
        is_sample=bool(raw.get("is_sample") or str(data_source).lower().startswith("sample")),
        is_synthetic=bool(raw.get("is_synthetic") or str(data_source).lower().startswith(("synthetic", "mock"))),
        dusd_status=dusd,
        raw=raw,
    )
