from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Iterable, Mapping

from .venue_market_snapshot_schema import VenueMarketSnapshot, normalize_venue_snapshot
from .source_policy import evaluate_source_policy


def _to_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        return float(value)
    except Exception:
        return default


@dataclass(frozen=True)
class VenueHealthStatus:
    venue: str
    canonical_symbol: str
    execution_symbol: str
    healthy: bool
    venue_live_allowed: bool
    score: float
    spread_bps: float
    depth_notional: float
    freshness_sec: float
    orderbook_age_sec: float
    websocket_lag_sec: float
    block_reasons: tuple[str, ...]
    warnings: tuple[str, ...]
    source_policy: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["block_reasons"] = list(self.block_reasons)
        data["warnings"] = list(self.warnings)
        return data


def _unique(values: Iterable[str]) -> tuple[str, ...]:
    return tuple(sorted({str(v) for v in values if str(v)}))


def evaluate_venue_health(
    snapshot: VenueMarketSnapshot | Mapping[str, Any],
    *,
    mode: str = "paper",
    max_source_freshness_sec: float = 180.0,
    max_orderbook_age_sec: float = 30.0,
    max_websocket_lag_sec: float = 10.0,
    max_last_trade_age_sec: float = 30.0,
    max_spread_bps: float = 5.0,
    min_depth_notional: float = 10_000.0,
) -> VenueHealthStatus:
    snap = snapshot if isinstance(snapshot, VenueMarketSnapshot) else normalize_venue_snapshot(snapshot)
    reasons: list[str] = []
    warnings: list[str] = []

    if snap.source_freshness_sec > max_source_freshness_sec:
        reasons.append("VENUE_STALE")
    if snap.orderbook_age_sec > max_orderbook_age_sec:
        reasons.append("ORDERBOOK_STALE")
    if snap.websocket_lag_sec > max_websocket_lag_sec:
        reasons.append("WEBSOCKET_LAG_TOO_HIGH")
    if snap.last_trade_age_sec > max_last_trade_age_sec:
        reasons.append("LAST_TRADE_STALE")
    if snap.spread_bps > max_spread_bps:
        reasons.append("SPREAD_TOO_WIDE")
    if snap.depth_notional < min_depth_notional:
        reasons.append("DEPTH_INSUFFICIENT")
    if snap.mark_price <= 0 or snap.index_price <= 0 or snap.mid_price <= 0:
        reasons.append("INVALID_PRICE_SNAPSHOT")
    if snap.is_fallback or snap.is_sample or snap.is_synthetic:
        reasons.append("NON_LIVE_EXECUTION_DATA_SOURCE")
    if snap.venue == "standx" and snap.dusd_status is not None and not snap.dusd_status.healthy:
        reasons.extend(snap.dusd_status.block_reasons)
        reasons.append("DUSD_RISK")

    policy = evaluate_source_policy(
        source=snap.data_source,
        venue=snap.venue,
        mode=mode,
        venue_live_allowed=snap.venue_live_allowed,
        data_fresh=not any(r in reasons for r in ["VENUE_STALE", "ORDERBOOK_STALE", "WEBSOCKET_LAG_TOO_HIGH", "LAST_TRADE_STALE"]),
        is_fallback=snap.is_fallback,
        is_sample=snap.is_sample,
        is_synthetic=snap.is_synthetic,
        extra_block_reasons=reasons,
    )
    reasons.extend(policy.block_reasons)
    warnings.extend(policy.warnings)

    penalty = 0.0
    penalty += min(0.25, snap.spread_bps / max(max_spread_bps, 1.0) * 0.20)
    if min_depth_notional > 0:
        penalty += max(0.0, min(0.25, (min_depth_notional - snap.depth_notional) / min_depth_notional * 0.25))
    penalty += min(0.20, snap.orderbook_age_sec / max(max_orderbook_age_sec, 1.0) * 0.10)
    penalty += min(0.20, snap.source_freshness_sec / max(max_source_freshness_sec, 1.0) * 0.10)
    score = max(0.0, min(1.0, 1.0 - penalty))

    block_reasons = _unique(reasons)
    healthy = not block_reasons
    return VenueHealthStatus(
        venue=snap.venue,
        canonical_symbol=snap.canonical_symbol,
        execution_symbol=snap.execution_symbol,
        healthy=healthy,
        venue_live_allowed=bool(snap.venue_live_allowed and healthy and policy.live_order_source_allowed),
        score=score if healthy else min(score, 0.49),
        spread_bps=snap.spread_bps,
        depth_notional=snap.depth_notional,
        freshness_sec=snap.source_freshness_sec,
        orderbook_age_sec=snap.orderbook_age_sec,
        websocket_lag_sec=snap.websocket_lag_sec,
        block_reasons=block_reasons,
        warnings=_unique(warnings),
        source_policy=policy.to_dict(),
    )


def rank_venues_by_health(statuses: Iterable[VenueHealthStatus | Mapping[str, Any]]) -> list[dict[str, Any]]:
    normalized: list[VenueHealthStatus] = []
    for item in statuses:
        if isinstance(item, VenueHealthStatus):
            normalized.append(item)
        else:
            normalized.append(evaluate_venue_health(item))
    ranked = sorted(normalized, key=lambda s: (s.healthy, s.venue_live_allowed, s.score, s.depth_notional, -s.spread_bps), reverse=True)
    return [dict(status.to_dict(), rank=i + 1) for i, status in enumerate(ranked)]
