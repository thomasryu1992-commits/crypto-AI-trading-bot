from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Mapping

from crypto_ai_system.storage.latest import write_latest
from crypto_ai_system.venue.venue_control_gate import VenueControlGate
from crypto_ai_system.venue.venue_health_monitor import evaluate_venue_health

from .exchange_adapter_base import SUPPORTED_EXECUTION_VENUES
from .extended_adapter import ExtendedAdapter
from .hyperliquid_adapter import HyperliquidAdapter
from .standx_adapter import StandXAdapter


ADAPTERS = {
    "extended": ExtendedAdapter,
    "hyperliquid": HyperliquidAdapter,
    "standx": StandXAdapter,
}


@dataclass(frozen=True)
class RouteDecision:
    status: str
    mode: str
    selected_venue: str | None
    requested_venue: str | None
    backup_venue: str | None
    venue_rank: list[dict[str, Any]] = field(default_factory=list)
    block_reasons: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    adapter_result: dict[str, Any] | None = None
    live_order_executed: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class VenueRouter:
    """Step171 paper-only venue router.

    It chooses the best paper adapter using the OrderIntent venue, backup venue,
    and/or venue health score. It does not route live orders.
    """

    def __init__(self, venue_snapshots: list[Mapping[str, Any]] | None = None, cfg: Any = None) -> None:
        self.venue_snapshots = [dict(x) for x in (venue_snapshots or [])]
        self.cfg = cfg
        self.venue_control_gate = VenueControlGate(cfg=cfg)

    def route_order_intent(self, order_intent: Mapping[str, Any] | None, *, mode: str = "paper") -> RouteDecision:
        intent = dict(order_intent or {})
        mode = str(mode or intent.get("mode") or "paper").lower()
        if mode not in {"paper", "paper_forward"}:
            return RouteDecision(
                status="ROUTE_BLOCKED_NON_PAPER_MODE",
                mode=mode,
                selected_venue=None,
                requested_venue=str(intent.get("venue")) if intent.get("venue") else None,
                backup_venue=str(intent.get("backup_venue")) if intent.get("backup_venue") else None,
                block_reasons=["STEP171_PAPER_ONLY_NO_LIVE_EXECUTION"],
            )
        if not intent:
            return RouteDecision("ROUTE_BLOCKED_NO_ORDER_INTENT", mode, None, None, None, block_reasons=["ORDER_INTENT_MISSING"])
        if str(intent.get("status") or "").upper() not in {"CREATED", "VALIDATED", "ORDER_INTENT_READY"}:
            return RouteDecision("ROUTE_BLOCKED_INVALID_ORDER_INTENT_STATUS", mode, None, str(intent.get("venue") or ""), str(intent.get("backup_venue") or ""), block_reasons=["ORDER_INTENT_NOT_CREATED"])

        requested = str(intent.get("venue") or "").lower() or None
        backup = str(intent.get("backup_venue") or "").lower() or None
        rank = self._venue_rank()
        selected = self._select_venue(requested, backup, rank)
        if not selected:
            disabled = sorted(self.venue_control_gate.disabled_venues())
            status = "ROUTE_BLOCKED_BY_VENUE_CONTROL" if disabled else "ROUTE_BLOCKED_NO_SUPPORTED_VENUE"
            reason = "ALL_CANDIDATE_VENUES_DISABLED_BY_OPERATOR" if disabled else "NO_SUPPORTED_PAPER_VENUE"
            return RouteDecision(status, mode, None, requested, backup, rank, [reason], warnings=[f"disabled_venues={disabled}"] if disabled else [])
        if self.venue_control_gate.is_disabled(selected):
            return RouteDecision(
                "ROUTE_BLOCKED_BY_VENUE_CONTROL",
                mode,
                selected,
                requested,
                backup,
                rank,
                ["VENUE_DISABLED_BY_OPERATOR"],
            )
        if selected not in ADAPTERS:
            return RouteDecision("ROUTE_BLOCKED_UNSUPPORTED_VENUE", mode, selected, requested, backup, rank, ["UNSUPPORTED_EXECUTION_VENUE"])
        snapshot = self._snapshot_for(selected)
        adapter = ADAPTERS[selected](snapshot)
        result = adapter.place_order({**intent, "mode": "paper", "venue": selected})
        status = "ROUTED_TO_PAPER_ADAPTER" if result.get("accepted") else "PAPER_ADAPTER_REJECTED"
        blocks = list(result.get("block_reasons") or [])
        return RouteDecision(
            status=status,
            mode="paper",
            selected_venue=selected,
            requested_venue=requested,
            backup_venue=backup,
            venue_rank=rank,
            block_reasons=blocks,
            warnings=list(result.get("warnings") or []),
            adapter_result=result,
            live_order_executed=bool(result.get("live_order_executed", False)),
        )

    def _snapshot_for(self, venue: str) -> dict[str, Any]:
        for snap in self.venue_snapshots:
            if str(snap.get("venue") or "").lower() == venue:
                return dict(snap)
        return {"venue": venue, "canonical_symbol": "BTC-PERP", "execution_symbol": "BTC-USD" if venue != "hyperliquid" else "BTC"}

    def _venue_rank(self) -> list[dict[str, Any]]:
        rank: list[dict[str, Any]] = []
        disabled = self.venue_control_gate.disabled_venues()
        for snap in self.venue_snapshots:
            venue = str(snap.get("venue") or "").lower()
            if venue not in SUPPORTED_EXECUTION_VENUES:
                continue
            health = evaluate_venue_health(snap, mode="paper").to_dict()
            block_reasons = list(health.get("block_reasons") or [])
            healthy = bool(health.get("healthy"))
            if venue in disabled:
                healthy = False
                block_reasons.append("VENUE_DISABLED_BY_OPERATOR")
            rank.append({
                "venue": venue,
                "score": float(health.get("score") or 0.0),
                "healthy": healthy,
                "disabled_by_operator": venue in disabled,
                "block_reasons": sorted(set(block_reasons)),
                "spread_bps": health.get("spread_bps"),
                "depth_notional": health.get("depth_notional"),
            })
        rank.sort(key=lambda x: (bool(x.get("healthy")), float(x.get("score") or 0.0)), reverse=True)
        return rank

    def _select_venue(self, requested: str | None, backup: str | None, rank: list[dict[str, Any]]) -> str | None:
        healthy = {str(x.get("venue")): bool(x.get("healthy")) for x in rank}
        disabled = self.venue_control_gate.disabled_venues()
        for venue in [requested, backup]:
            if venue in SUPPORTED_EXECUTION_VENUES and venue not in disabled and healthy.get(venue, True):
                return venue
        for item in rank:
            venue = str(item.get("venue"))
            if venue in SUPPORTED_EXECUTION_VENUES and venue not in disabled and bool(item.get("healthy")):
                return venue
        return None


def route_paper_order_intent(
    order_intent: Mapping[str, Any] | None,
    *,
    venue_snapshots: list[Mapping[str, Any]] | None = None,
    mode: str = "paper",
    cfg: Any = None,
    storage_dir: str | Path | None = None,
) -> dict[str, Any]:
    decision = VenueRouter(venue_snapshots=venue_snapshots, cfg=cfg).route_order_intent(order_intent, mode=mode)
    result = decision.to_dict()
    if storage_dir is not None:
        write_latest(Path(storage_dir) / "latest" / "step171_paper_multi_venue_route.json", result)
    return result
