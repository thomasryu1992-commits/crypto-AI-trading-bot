from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Iterable, Mapping

from .venue_health_monitor import VenueHealthStatus, evaluate_venue_health

VENUE_BLOCK_REASON_ENUM = (
    "VENUE_STALE",
    "ORDERBOOK_STALE",
    "WEBSOCKET_LAG_TOO_HIGH",
    "LAST_TRADE_STALE",
    "SPREAD_TOO_WIDE",
    "DEPTH_INSUFFICIENT",
    "PRICE_DIVERGENCE",
    "DUSD_RISK",
    "RECONCILIATION_MISMATCH",
    "KILL_SWITCH_ACTIVE",
    "VENUE_LIVE_NOT_APPROVED",
    "UNSUPPORTED_EXECUTION_VENUE",
)


def _as_list(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    if isinstance(value, tuple) or isinstance(value, set):
        return list(value)
    return [value]


def _clean_reasons(values: Iterable[Any]) -> list[str]:
    return sorted({str(v) for v in values if str(v)})


def _to_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        return float(value)
    except Exception:
        return default


@dataclass(frozen=True)
class VenueExecutionContext:
    preferred_venue: str | None
    backup_venue: str | None
    venue_rank: list[dict[str, Any]]
    venue_health_score: float
    exchange_execution_score: float
    venue_block_reasons: dict[str, list[str]]
    flattened_venue_block_reasons: list[str]
    venue_health_status: dict[str, dict[str, Any]]
    eligible_venues: list[str]
    venue_execution_allowed: bool

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _coerce_health_item(item: Any, *, mode: str) -> dict[str, Any] | None:
    if isinstance(item, VenueHealthStatus):
        return item.to_dict()
    if isinstance(item, Mapping):
        data = dict(item)
        if "score" in data and "healthy" in data and "venue" in data:
            # Already looks like a VenueHealthStatus/venue_rank item.
            data.setdefault("block_reasons", list(data.get("block_reasons") or []))
            data.setdefault("warnings", list(data.get("warnings") or []))
            data.setdefault("venue_live_allowed", bool(data.get("venue_live_allowed", False)))
            return data
        try:
            return evaluate_venue_health(data, mode=mode).to_dict()
        except Exception:
            return None
    return None


def _extract_health_payload(snapshot: Mapping[str, Any]) -> list[Any]:
    # Accept several names so future adapter modules can attach venue status
    # without changing the ResearchSignal builder contract.
    for key in (
        "venue_health",
        "venue_health_status",
        "venue_healthes",
        "venue_statuses",
        "venue_market_snapshots",
        "venue_snapshots",
    ):
        items = _as_list(snapshot.get(key))
        if items:
            return items

    # If a single execution venue snapshot is embedded in the research snapshot,
    # evaluate it as a one-venue context.
    if snapshot.get("venue") or snapshot.get("execution_venue") or snapshot.get("preferred_venue"):
        single = dict(snapshot)
        if snapshot.get("execution_venue") and not single.get("venue"):
            single["venue"] = snapshot.get("execution_venue")
        if snapshot.get("execution_source") and not single.get("source"):
            single["source"] = snapshot.get("execution_source")
        return [single]
    return []


def build_venue_execution_context(
    snapshot: Mapping[str, Any] | None,
    *,
    mode: str = "paper",
    require_venue_data: bool = False,
) -> VenueExecutionContext:
    """Build venue-aware execution fields for ResearchSignal v2.

    Step169 does not place orders. It only enriches ResearchSignal with the
    venue ranking and venue block reasons that the Step170 Production Entry Gate
    will use before any OrderIntent can be created.
    """
    snap = dict(snapshot or {})
    raw_items = _extract_health_payload(snap)
    health_items = [x for x in (_coerce_health_item(item, mode=mode) for item in raw_items) if x]

    if not health_items:
        fallback_context = VenueExecutionContext(
            preferred_venue=None,
            backup_venue=None,
            venue_rank=[],
            venue_health_score=0.0,
            exchange_execution_score=0.0,
            venue_block_reasons={},
            flattened_venue_block_reasons=["VENUE_DATA_MISSING"] if require_venue_data else [],
            venue_health_status={},
            eligible_venues=[],
            venue_execution_allowed=False if require_venue_data else True,
        )
        return fallback_context

    # Re-rank any pre-computed health dicts using the same deterministic sort
    # as venue_health_monitor.rank_venues_by_health, without re-evaluating them
    # and losing already-normalized market fields.
    ranked_base = sorted(
        health_items,
        key=lambda item: (
            bool(item.get("healthy")),
            bool(item.get("venue_live_allowed")),
            _to_float(item.get("score"), 0.0),
            _to_float(item.get("depth_notional"), 0.0),
            -_to_float(item.get("spread_bps"), 0.0),
        ),
        reverse=True,
    )
    ranked = [dict(item, rank=i + 1) for i, item in enumerate(ranked_base)]
    venue_health_status = {str(item.get("venue")): dict(item) for item in ranked}

    eligible = [
        str(item.get("venue"))
        for item in ranked
        if bool(item.get("healthy")) and (mode != "live" or bool(item.get("venue_live_allowed")))
    ]
    preferred = eligible[0] if eligible else None
    backup = eligible[1] if len(eligible) > 1 else None

    venue_reasons: dict[str, list[str]] = {}
    for item in ranked:
        venue = str(item.get("venue") or "unknown")
        reasons = _clean_reasons(item.get("block_reasons") or [])
        if reasons:
            venue_reasons[venue] = reasons

    flattened = _clean_reasons(reason for reasons in venue_reasons.values() for reason in reasons)
    top_score = _to_float(ranked[0].get("score"), 0.0) if ranked else 0.0
    healthy_ratio = len(eligible) / max(1, len(ranked))
    execution_score = round(max(0.0, min(1.0, (top_score * 0.70) + (healthy_ratio * 0.30))), 6)

    return VenueExecutionContext(
        preferred_venue=preferred,
        backup_venue=backup,
        venue_rank=ranked,
        venue_health_score=round(top_score, 6),
        exchange_execution_score=execution_score,
        venue_block_reasons=venue_reasons,
        flattened_venue_block_reasons=flattened,
        venue_health_status=venue_health_status,
        eligible_venues=eligible,
        venue_execution_allowed=bool(preferred),
    )
