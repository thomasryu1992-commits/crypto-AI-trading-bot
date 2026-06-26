from __future__ import annotations

import asyncio
import time
from dataclasses import asdict, dataclass, field
from typing import Any, Callable, Mapping

from crypto_ai_system.trading.permission_gate import evaluate_trade_permission
from crypto_ai_system.trading.production_entry_gate import ProductionEntryGate, _candidate_side  # compatibility helpers
from crypto_ai_system.venue.venue_control_gate import VenueControlGate
from crypto_ai_system.venue.venue_health_gate import VenueHealthGate

from .gate_result import EXCEPTION, FAIL, TIMEOUT, RuntimeGateResult, coerce_gate_result
from .gate_timeout_policy import GateTimeoutPolicy, timeout_policy_from_config


@dataclass(frozen=True)
class ParallelGateRunnerDecision:
    status: str
    passed: bool
    gate_results: list[dict[str, Any]] = field(default_factory=list)
    block_reasons: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    latency_ms: float = 0.0
    timed_out: bool = False
    total_budget_ms: float = 300.0
    budget_exceeded: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class ParallelGateRunner:
    """Run independent Hot Path gates concurrently with fail-closed semantics.

    Parallel group:
    - DataQualityGate
    - LiquidityGate
    - ResearchSignalGate
    - VenueHealthGate

    Sequential final gates are intentionally not run here. They remain in the
    ProductionEntryGate compatibility layer until Step174+ order lifecycle work.
    """

    def __init__(self, cfg: Any = None, timeout_policy: GateTimeoutPolicy | None = None) -> None:
        self.cfg = cfg
        self.timeout_policy = timeout_policy or timeout_policy_from_config(cfg)
        self.production_entry_gate = ProductionEntryGate(cfg=cfg)
        self.venue_control_gate = VenueControlGate(cfg=cfg)
        self.venue_health_gate = VenueHealthGate(cfg=cfg)

    def run(
        self,
        *,
        entry_candidate: Mapping[str, Any] | None,
        research_signal: Mapping[str, Any] | None,
        venue_snapshots: list[Mapping[str, Any]] | None = None,
        mode: str = "paper",
    ) -> ParallelGateRunnerDecision:
        try:
            return asyncio.run(self.run_async(
                entry_candidate=entry_candidate,
                research_signal=research_signal,
                venue_snapshots=venue_snapshots,
                mode=mode,
            ))
        except RuntimeError:
            # In case caller already owns an event loop, use a fresh loop.
            loop = asyncio.new_event_loop()
            try:
                return loop.run_until_complete(self.run_async(
                    entry_candidate=entry_candidate,
                    research_signal=research_signal,
                    venue_snapshots=venue_snapshots,
                    mode=mode,
                ))
            finally:
                loop.close()

    async def run_async(
        self,
        *,
        entry_candidate: Mapping[str, Any] | None,
        research_signal: Mapping[str, Any] | None,
        venue_snapshots: list[Mapping[str, Any]] | None = None,
        mode: str = "paper",
    ) -> ParallelGateRunnerDecision:
        started = time.perf_counter()
        candidate = dict(entry_candidate or {})
        signal = dict(research_signal or {})
        snapshots = [dict(x) for x in (venue_snapshots or [])]
        mode = str(mode or candidate.get("mode") or signal.get("mode") or "paper").lower()

        if not candidate:
            result = RuntimeGateResult("RequiredInputGate", False, FAIL, ["ENTRY_CANDIDATE_MISSING"])
            return self._decision([result], started)
        if not signal:
            result = RuntimeGateResult("RequiredInputGate", False, FAIL, ["RESEARCH_SIGNAL_MISSING"])
            return self._decision([result], started)

        permission = evaluate_trade_permission(signal, cfg=self.cfg)
        selected_venue = str(candidate.get("preferred_venue") or permission.preferred_venue or signal.get("preferred_venue") or "") or None
        side = _candidate_side(candidate, signal)

        candidate_venues = [
            str(candidate.get("preferred_venue") or ""),
            str(candidate.get("backup_venue") or ""),
            str(signal.get("preferred_venue") or ""),
            str(signal.get("backup_venue") or ""),
        ]
        jobs: list[tuple[str, Callable[[], Any]]] = [
            (
                "DataQualityGate",
                lambda: self.production_entry_gate.data_quality_gate(candidate, signal, selected_venue, mode),
            ),
            (
                "LiquidityGate",
                lambda: self.production_entry_gate.liquidity_gate(snapshots, selected_venue),
            ),
            (
                "ResearchSignalGate",
                lambda: self.production_entry_gate.research_signal_gate(candidate, signal, permission, side),
            ),
            (
                "VenueControlGate",
                lambda: self.venue_control_gate.evaluate(
                    selected_venue=selected_venue,
                    candidate_venues=candidate_venues,
                    venue_snapshots=snapshots,
                    mode=mode,
                ),
            ),
            (
                "VenueHealthGate",
                lambda: self.venue_health_gate.evaluate(venue_snapshots=snapshots, selected_venue=selected_venue, mode=mode),
            ),
        ]
        gate_results = await asyncio.gather(*(self._run_one(name, fn) for name, fn in jobs))
        return self._decision(gate_results, started)

    async def _run_one(self, name: str, func: Callable[[], Any]) -> RuntimeGateResult:
        started = time.perf_counter()
        timeout_ms = max(1.0, float(self.timeout_policy.timeout_for(name)))
        try:
            raw = await asyncio.wait_for(asyncio.to_thread(func), timeout=timeout_ms / 1000.0)
            latency_ms = (time.perf_counter() - started) * 1000.0
            result = coerce_gate_result(raw, name=name, latency_ms=round(latency_ms, 6))
            if not result.passed and not result.block_reasons:
                return RuntimeGateResult(
                    name=result.name,
                    passed=False,
                    status=result.status or FAIL,
                    block_reasons=[f"{name.upper()}_FAILED"],
                    warnings=list(result.warnings),
                    details=dict(result.details),
                    latency_ms=result.latency_ms,
                )
            return result
        except asyncio.TimeoutError:
            latency_ms = (time.perf_counter() - started) * 1000.0
            return RuntimeGateResult(
                name=name,
                passed=False,
                status=TIMEOUT,
                block_reasons=[f"{name.upper()}_TIMEOUT"],
                details={"timeout_ms": timeout_ms},
                latency_ms=round(latency_ms, 6),
                timeout=True,
            )
        except Exception as exc:
            latency_ms = (time.perf_counter() - started) * 1000.0
            return RuntimeGateResult(
                name=name,
                passed=False,
                status=EXCEPTION,
                block_reasons=[f"{name.upper()}_EXCEPTION"],
                details={"exception_type": type(exc).__name__},
                latency_ms=round(latency_ms, 6),
                exception=str(exc),
            )

    def _decision(self, gate_results: list[RuntimeGateResult], started: float) -> ParallelGateRunnerDecision:
        latency_ms = (time.perf_counter() - started) * 1000.0
        blocks = sorted({reason for gate in gate_results for reason in gate.block_reasons if reason})
        warnings = sorted({reason for gate in gate_results for reason in gate.warnings if reason})
        timed_out = any(g.timeout for g in gate_results)
        budget_exceeded = latency_ms > float(self.timeout_policy.total_hot_path_budget_ms)
        if budget_exceeded:
            blocks.append("TOTAL_HOT_PATH_BUDGET_EXCEEDED")
        passed = all(g.passed for g in gate_results) and not blocks
        return ParallelGateRunnerDecision(
            status="PARALLEL_GATES_PASSED" if passed else "PARALLEL_GATES_FAILED_CLOSED",
            passed=passed,
            gate_results=[g.to_dict() for g in gate_results],
            block_reasons=blocks,
            warnings=warnings,
            latency_ms=round(latency_ms, 6),
            timed_out=timed_out,
            total_budget_ms=float(self.timeout_policy.total_hot_path_budget_ms),
            budget_exceeded=budget_exceeded,
        )
