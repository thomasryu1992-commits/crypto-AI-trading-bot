from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Mapping

from crypto_ai_system.storage.latest import write_latest
from crypto_ai_system.venue.venue_health_monitor import evaluate_venue_health

from .exchange_adapter_base import SUPPORTED_EXECUTION_VENUES, to_float
from .order_state_machine import OrderStateMachine
from .shadow_exchange_adapter import ShadowExchangeAdapter
from .venue_reconciliation import VenueReconciliation


@dataclass(frozen=True)
class ShadowExecutionResult:
    status: str
    mode: str
    selected_venue: str | None
    order_intent_id: str | None
    adapter_result: dict[str, Any] | None
    reconciliation_result: dict[str, Any] | None
    lifecycle: dict[str, Any]
    block_reasons: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    live_order_executed: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class ShadowExecutionEngine:
    """Step174 shadow execution engine.

    It builds venue-specific payloads, simulates ACK/fill state transitions, and
    runs reconciliation without ever sending a live order.
    """

    def __init__(self, venue_snapshots: list[Mapping[str, Any]] | None = None, cfg: Any = None) -> None:
        self.venue_snapshots = [dict(x) for x in (venue_snapshots or [])]
        self.cfg = cfg

    def execute(self, order_intent: Mapping[str, Any] | None, *, mode: str = "shadow") -> ShadowExecutionResult:
        intent = dict(order_intent or {})
        state_machine = OrderStateMachine(intent, mode="shadow")
        if mode not in {"shadow", "paper_shadow"}:
            state_machine.lifecycle.fail("REJECTED", reason="SHADOW_ENGINE_MODE_REQUIRED", details={"mode": mode})
            return self._result("SHADOW_REJECTED", None, intent, None, None, state_machine, ["SHADOW_ENGINE_MODE_REQUIRED"])
        if bool(intent.get("live_order_requested") or intent.get("live_order_executed")):
            state_machine.lifecycle.fail("REJECTED", reason="LIVE_ORDER_BLOCKED_IN_SHADOW_ENGINE")
            return self._result("SHADOW_REJECTED", None, intent, None, None, state_machine, ["LIVE_ORDER_BLOCKED_IN_SHADOW_ENGINE"])

        state_machine.validate()
        if state_machine.lifecycle.state == "REJECTED":
            return self._result("SHADOW_REJECTED", None, intent, None, None, state_machine, list(state_machine.lifecycle.block_reasons))

        venue = self._select_venue(intent)
        if not venue:
            state_machine.lifecycle.fail("REJECTED", reason="NO_SUPPORTED_SHADOW_VENUE")
            return self._result("SHADOW_REJECTED", None, intent, None, None, state_machine, ["NO_SUPPORTED_SHADOW_VENUE"])
        snapshot = self._snapshot_for(venue)
        health = evaluate_venue_health(snapshot, mode="paper").to_dict()
        if not bool(health.get("healthy")):
            state_machine.lifecycle.fail("REJECTED", reason="VENUE_HEALTH_BLOCKED", details=health)
            return self._result("SHADOW_REJECTED", venue, intent, None, None, state_machine, list(health.get("block_reasons") or ["VENUE_HEALTH_BLOCKED"]))

        state_machine.routed(venue)
        adapter = ShadowExchangeAdapter(venue, snapshot)
        payload = adapter.build_shadow_payload({**intent, "venue": venue})
        state_machine.shadow_sent(payload)
        adapter_result = adapter.send_shadow_order({**intent, "venue": venue})
        if not bool(adapter_result.get("accepted")):
            state_machine.lifecycle.fail("REJECTED", reason="SHADOW_ADAPTER_REJECTED", details=adapter_result)
            return self._result("SHADOW_REJECTED", venue, intent, adapter_result, None, state_machine, list(adapter_result.get("block_reasons") or ["SHADOW_ADAPTER_REJECTED"]))
        state_machine.acked_simulated(adapter_result)
        fill = self._simulated_fill(intent, snapshot, adapter_result)
        state_machine.filled(fill)
        reconciliation = VenueReconciliation().reconcile_shadow(intent, adapter_result).to_dict()
        state_machine.reconciled(reconciliation)
        status = "SHADOW_RECONCILED" if bool(reconciliation.get("reconciled")) else "SHADOW_RECONCILIATION_MISMATCH"
        blocks = list(reconciliation.get("block_reasons") or [])
        return self._result(status, venue, intent, adapter_result, reconciliation, state_machine, blocks, warnings=list(adapter_result.get("warnings") or []))

    def _select_venue(self, intent: Mapping[str, Any]) -> str | None:
        candidates = [
            str(intent.get("venue") or "").lower(),
            str(intent.get("preferred_venue") or "").lower(),
            str(intent.get("backup_venue") or "").lower(),
        ]
        healthy_scores: list[tuple[float, str]] = []
        for snap in self.venue_snapshots:
            venue = str(snap.get("venue") or "").lower()
            if venue not in SUPPORTED_EXECUTION_VENUES:
                continue
            health = evaluate_venue_health(snap, mode="paper").to_dict()
            if bool(health.get("healthy")):
                healthy_scores.append((float(health.get("score") or 0.0), venue))
        healthy = {venue for _, venue in healthy_scores}
        for venue in candidates:
            if venue in SUPPORTED_EXECUTION_VENUES and (not healthy or venue in healthy):
                return venue
        if healthy_scores:
            healthy_scores.sort(reverse=True)
            return healthy_scores[0][1]
        return None

    def _snapshot_for(self, venue: str) -> dict[str, Any]:
        for snap in self.venue_snapshots:
            if str(snap.get("venue") or "").lower() == venue:
                return dict(snap)
        return {"venue": venue, "canonical_symbol": "BTC-PERP", "execution_symbol": "BTC" if venue == "hyperliquid" else "BTC-USD", "mid_price": 0.0}

    def _simulated_fill(self, intent: Mapping[str, Any], snapshot: Mapping[str, Any], adapter_result: Mapping[str, Any]) -> dict[str, Any]:
        side = str(adapter_result.get("side") or intent.get("side") or "").upper()
        price = to_float(intent.get("entry_price"), 0.0)
        bid = to_float(snapshot.get("bid_price"), 0.0)
        ask = to_float(snapshot.get("ask_price"), 0.0)
        mid = to_float(snapshot.get("mid_price") or snapshot.get("mark_price") or snapshot.get("index_price"), price)
        fill_price = ask if side == "BUY" and ask > 0 else bid if side == "SELL" and bid > 0 else mid
        return {
            "status": "SHADOW_FILL_SIMULATED",
            "filled_quantity": to_float(intent.get("quantity"), 0.0),
            "filled_price": fill_price,
            "live_order_executed": False,
        }

    def _result(self, status: str, venue: str | None, intent: Mapping[str, Any], adapter_result: Mapping[str, Any] | None, reconciliation: Mapping[str, Any] | None, state_machine: OrderStateMachine, block_reasons: list[str] | None = None, warnings: list[str] | None = None) -> ShadowExecutionResult:
        return ShadowExecutionResult(
            status=status,
            mode="shadow",
            selected_venue=venue,
            order_intent_id=str(intent.get("order_intent_id")) if intent.get("order_intent_id") else None,
            adapter_result=dict(adapter_result) if adapter_result else None,
            reconciliation_result=dict(reconciliation) if reconciliation else None,
            lifecycle=state_machine.to_dict(),
            block_reasons=list(block_reasons or []),
            warnings=list(warnings or []),
            live_order_executed=False,
        )


def run_shadow_execution(
    order_intent: Mapping[str, Any],
    *,
    venue_snapshots: list[Mapping[str, Any]] | None = None,
    mode: str = "shadow",
    storage_dir: str | Path | None = None,
) -> dict[str, Any]:
    result = ShadowExecutionEngine(venue_snapshots=venue_snapshots).execute(order_intent, mode=mode).to_dict()
    if storage_dir is not None:
        write_latest(Path(storage_dir) / "latest" / "step174_shadow_execution_result.json", result)
    return result
