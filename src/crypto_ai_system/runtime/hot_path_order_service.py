from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Mapping

from crypto_ai_system.events.event_envelope import EventEnvelope
from crypto_ai_system.events.local_jsonl_event_bus import LocalJsonlEventBus
from crypto_ai_system.execution.venue_router import VenueRouter
from crypto_ai_system.execution.shadow_execution_engine import ShadowExecutionEngine
from crypto_ai_system.trading.production_entry_gate import ProductionEntryGate

from .hot_path_result import HotPathResult
from .parallel_gate_runner import ParallelGateRunner


HOT_PATH_LIVE_BLOCK_REASON = "STEP172_HOT_PATH_LIVE_EXECUTION_DISABLED"
ALLOWED_HOT_PATH_EXECUTION_MODES = {"paper", "paper_forward", "shadow"}


def _cfg_get(cfg: Any, path: str, default: Any) -> Any:
    if cfg is None:
        return default
    getter = getattr(cfg, "get", None)
    if callable(getter):
        try:
            return getter(path, default)
        except Exception:
            return default
    if isinstance(cfg, Mapping):
        node: Any = cfg
        for part in path.split("."):
            if not isinstance(node, Mapping) or part not in node:
                return default
            node = node[part]
        return node
    return default


def _event_bus_from_config(cfg: Any = None) -> LocalJsonlEventBus:
    path = _cfg_get(cfg, "event_bus.local_jsonl_path", "data/events/hot_path_events.jsonl")
    dlq = _cfg_get(cfg, "event_bus.dead_letter_path", "data/events/dead_letter.jsonl")
    timeout_ms = float(_cfg_get(cfg, "event_bus.publish_timeout_ms", 20.0))
    return LocalJsonlEventBus(path=path, dead_letter_path=dlq, publish_timeout_ms=timeout_ms)


class HotPathOrderService:
    """v5 Hot Path service.

    Responsibilities:
    - evaluate entry candidate gates;
    - create an OrderIntent through the compatibility ProductionEntryGate;
    - route paper orders through the Step171 VenueRouter;
    - publish all signal/decision/execution events to EventBus.

    It deliberately does not write DB/store records, Telegram reports,
    spreadsheets, feedback reports, or dashboards. Those belong to the Cold Path.
    """

    def __init__(self, cfg: Any = None, event_bus: Any = None) -> None:
        self.cfg = cfg
        self.event_bus = event_bus or _event_bus_from_config(cfg)
        self.production_entry_gate = ProductionEntryGate(cfg=cfg)
        self.parallel_gate_runner = ParallelGateRunner(cfg=cfg)

    def process_entry_candidate(
        self,
        *,
        entry_candidate: Mapping[str, Any] | None,
        research_signal: Mapping[str, Any] | None,
        venue_snapshots: list[Mapping[str, Any]] | None = None,
        risk_state: Mapping[str, Any] | None = None,
        execution_state: Mapping[str, Any] | None = None,
        mode: str = "paper",
    ) -> dict[str, Any]:
        started = time.perf_counter()
        candidate = dict(entry_candidate or {})
        signal = dict(research_signal or {})
        snapshots = [dict(x) for x in (venue_snapshots or [])]
        mode = str(mode or candidate.get("mode") or signal.get("mode") or "paper").lower()
        correlation_id = str(candidate.get("candidate_id") or signal.get("signal_id") or candidate.get("idempotency_key") or "hot_path")

        publish_results: list[dict[str, Any]] = []
        publish_results.append(
            self.event_bus.publish(
                EventEnvelope(
                    event_type="signal.entry_candidate",
                    payload={"entry_candidate": candidate, "research_signal_id": signal.get("signal_id"), "mode": mode},
                    correlation_id=correlation_id,
                )
            ).to_dict()
        )

        if mode not in ALLOWED_HOT_PATH_EXECUTION_MODES:
            gate_dict = {
                "production_entry_gate_applied": False,
                "order_intent_allowed": False,
                "status": "BLOCKED_BY_HOT_PATH_MODE_POLICY",
                "mode": mode,
                "block_reasons": [HOT_PATH_LIVE_BLOCK_REASON],
                "warnings": [],
                "order_intent": None,
            }
            publish_results.append(
                self.event_bus.publish(
                    EventEnvelope(
                        event_type="decision.hot_path_blocked",
                        payload=gate_dict,
                        correlation_id=correlation_id,
                    )
                ).to_dict()
            )
            latency_ms = (time.perf_counter() - started) * 1000.0
            return HotPathResult(
                status="BLOCKED_BY_HOT_PATH_MODE_POLICY",
                mode=mode,
                order_intent_id=None,
                order_intent_allowed=False,
                selected_venue=None,
                gate_decision=gate_dict,
                route_result=None,
                parallel_gate_decision=None,
                event_publish_results=publish_results,
                latency_ms=round(latency_ms, 6),
                live_order_executed=False,
                block_reasons=[HOT_PATH_LIVE_BLOCK_REASON],
                cold_path_handoff=any(x.get("ok") for x in publish_results),
            ).to_dict()

        if snapshots:
            best_snapshot = snapshots[0]
            publish_results.append(
                self.event_bus.publish(
                    EventEnvelope(
                        event_type="market.snapshot",
                        payload={
                            "symbol": candidate.get("canonical_symbol") or candidate.get("symbol"),
                            "timeframe": candidate.get("timeframe"),
                            "venue_prices": {str(s.get("venue")): s.get("mid_price") or s.get("mark_price") for s in snapshots},
                            "spread_bps": best_snapshot.get("spread_bps"),
                            "depth": best_snapshot.get("depth_notional"),
                            "funding": best_snapshot.get("funding_rate"),
                            "open_interest": best_snapshot.get("open_interest"),
                            "cvd": candidate.get("cvd"),
                            "regime": signal.get("market_condition"),
                            "venue_snapshots": snapshots,
                        },
                        correlation_id=correlation_id,
                    )
                ).to_dict()
            )

        # Step173: run independent Hot Path gates in parallel before the
        # compatibility ProductionEntryGate executes the remaining sequential
        # checks. Fail-closed: timeout/exception/required missing blocks here.
        gate_mode = "paper" if mode == "shadow" else mode
        parallel = self.parallel_gate_runner.run(
            entry_candidate=candidate,
            research_signal=signal,
            venue_snapshots=snapshots,
            mode=gate_mode,
        )
        parallel_dict = parallel.to_dict()
        publish_results.append(
            self.event_bus.publish(
                EventEnvelope(
                    event_type="decision.parallel_gate_runner",
                    payload=parallel_dict,
                    correlation_id=correlation_id,
                )
            ).to_dict()
        )
        if not parallel.passed:
            publish_results.append(
                self.event_bus.publish(
                    EventEnvelope(
                        event_type="missed_trade.blocked_candidate",
                        payload={"entry_candidate": candidate, "parallel_gate_decision": parallel_dict},
                        correlation_id=correlation_id,
                    )
                ).to_dict()
            )
            latency_ms = (time.perf_counter() - started) * 1000.0
            return HotPathResult(
                status="HOT_PATH_BLOCKED_BY_PARALLEL_GATE",
                mode=mode,
                order_intent_id=None,
                order_intent_allowed=False,
                selected_venue=None,
                gate_decision=parallel_dict,
                route_result=None,
                parallel_gate_decision=parallel_dict,
                event_publish_results=publish_results,
                latency_ms=round(latency_ms, 6),
                live_order_executed=False,
                block_reasons=list(parallel.block_reasons),
                warnings=list(parallel.warnings),
                cold_path_handoff=all(bool(x.get("ok")) for x in publish_results),
                direct_store_write_performed=False,
                direct_report_write_performed=False,
            ).to_dict()

        # Shadow mode is allowed through the Hot Path handoff, but actual shadow
        # adapter execution is deferred to a later step. It is handled as paper
        # routing here until Step174 shadow engine takes over.
        gate = self.production_entry_gate.evaluate(
            entry_candidate=candidate,
            research_signal=signal,
            venue_snapshots=snapshots,
            risk_state=risk_state or {},
            execution_state=execution_state or {},
            mode=gate_mode,
        )
        gate_dict = gate.to_dict()
        publish_results.append(
            self.event_bus.publish(
                EventEnvelope(
                    event_type="decision.production_entry_gate",
                    payload=gate_dict,
                    correlation_id=correlation_id,
                )
            ).to_dict()
        )

        route_result: dict[str, Any] | None = None
        if gate.order_intent_allowed and gate.order_intent:
            if mode == "shadow":
                shadow_result = ShadowExecutionEngine(venue_snapshots=snapshots, cfg=self.cfg).execute(gate.order_intent, mode="shadow").to_dict()
                route_result = shadow_result
                publish_results.append(
                    self.event_bus.publish(
                        EventEnvelope(
                            event_type="execution.shadow_route_result",
                            payload={"shadow_result": shadow_result, "order_intent": gate.order_intent},
                            correlation_id=correlation_id,
                        )
                    ).to_dict()
                )
                publish_results.append(
                    self.event_bus.publish(
                        EventEnvelope(
                            event_type="order_lifecycle.shadow_result",
                            payload={"lifecycle": shadow_result.get("lifecycle"), "shadow_result": shadow_result},
                            correlation_id=correlation_id,
                        )
                    ).to_dict()
                )
            else:
                router = VenueRouter(venue_snapshots=snapshots, cfg=self.cfg)
                route_result = router.route_order_intent(gate.order_intent, mode="paper").to_dict()
                publish_results.append(
                    self.event_bus.publish(
                        EventEnvelope(
                            event_type="execution.paper_route_result",
                            payload={"route_result": route_result, "order_intent": gate.order_intent},
                            correlation_id=correlation_id,
                        )
                    ).to_dict()
                )
        else:
            publish_results.append(
                self.event_bus.publish(
                    EventEnvelope(
                        event_type="missed_trade.blocked_candidate",
                        payload={"entry_candidate": candidate, "gate_decision": gate_dict},
                        correlation_id=correlation_id,
                    )
                ).to_dict()
            )

        latency_ms = (time.perf_counter() - started) * 1000.0
        live_executed = bool(route_result and route_result.get("live_order_executed"))
        status = "HOT_PATH_COMPLETED"
        if not gate.order_intent_allowed:
            status = "HOT_PATH_BLOCKED_BY_GATE"
        elif route_result and mode == "shadow" and route_result.get("status") != "SHADOW_RECONCILED":
            status = "HOT_PATH_SHADOW_BLOCKED"
        elif route_result and mode != "shadow" and route_result.get("status") != "ROUTED_TO_PAPER_ADAPTER":
            status = "HOT_PATH_ROUTE_BLOCKED"
        return HotPathResult(
            status=status,
            mode=mode,
            order_intent_id=(gate.order_intent or {}).get("order_intent_id") if gate.order_intent else None,
            order_intent_allowed=bool(gate.order_intent_allowed),
            selected_venue=gate.selected_venue,
            gate_decision=gate_dict,
            route_result=route_result,
            parallel_gate_decision=parallel_dict,
            event_publish_results=publish_results,
            latency_ms=round(latency_ms, 6),
            live_order_executed=live_executed,
            block_reasons=list(gate.block_reasons),
            warnings=list(gate.warnings),
            cold_path_handoff=all(bool(x.get("ok")) for x in publish_results),
            direct_store_write_performed=False,
            direct_report_write_performed=False,
        ).to_dict()


def run_hot_path_order_service(
    entry_candidate: Mapping[str, Any],
    research_signal: Mapping[str, Any],
    *,
    venue_snapshots: list[Mapping[str, Any]] | None = None,
    risk_state: Mapping[str, Any] | None = None,
    execution_state: Mapping[str, Any] | None = None,
    mode: str = "paper",
    event_bus_path: str | Path = "data/events/hot_path_events.jsonl",
) -> dict[str, Any]:
    service = HotPathOrderService(event_bus=LocalJsonlEventBus(path=event_bus_path))
    return service.process_entry_candidate(
        entry_candidate=entry_candidate,
        research_signal=research_signal,
        venue_snapshots=venue_snapshots,
        risk_state=risk_state,
        execution_state=execution_state,
        mode=mode,
    )
