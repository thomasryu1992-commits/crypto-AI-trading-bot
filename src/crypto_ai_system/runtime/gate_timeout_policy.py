from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Mapping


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


@dataclass(frozen=True)
class GateTimeoutPolicy:
    data_quality_gate_ms: float = 50.0
    research_signal_gate_ms: float = 20.0
    liquidity_gate_ms: float = 100.0
    venue_control_gate_ms: float = 30.0
    venue_health_gate_ms: float = 50.0
    strategy_condition_gate_ms: float = 30.0
    risk_guard_ms: float = 50.0
    execution_guard_ms: float = 50.0
    total_hot_path_budget_ms: float = 300.0

    def timeout_for(self, gate_name: str) -> float:
        key = gate_name.strip().lower()
        mapping = {
            "dataqualitygate": self.data_quality_gate_ms,
            "data_quality_gate": self.data_quality_gate_ms,
            "researchsignalgate": self.research_signal_gate_ms,
            "research_signal_gate": self.research_signal_gate_ms,
            "liquiditygate": self.liquidity_gate_ms,
            "liquidity_gate": self.liquidity_gate_ms,
            "venuecontrolgate": self.venue_control_gate_ms,
            "venue_control_gate": self.venue_control_gate_ms,
            "venuehealthgate": self.venue_health_gate_ms,
            "venue_health_gate": self.venue_health_gate_ms,
            "strategyconditiongate": self.strategy_condition_gate_ms,
            "strategy_condition_gate": self.strategy_condition_gate_ms,
            "riskguard": self.risk_guard_ms,
            "risk_guard": self.risk_guard_ms,
            "executionguard": self.execution_guard_ms,
            "execution_guard": self.execution_guard_ms,
        }
        return float(mapping.get(key, 50.0))

    def to_dict(self) -> dict[str, float]:
        return asdict(self)


def timeout_policy_from_config(cfg: Any = None) -> GateTimeoutPolicy:
    return GateTimeoutPolicy(
        data_quality_gate_ms=float(_cfg_get(cfg, "hot_path_timeouts.data_quality_gate_ms", 50.0)),
        research_signal_gate_ms=float(_cfg_get(cfg, "hot_path_timeouts.research_signal_gate_ms", 20.0)),
        liquidity_gate_ms=float(_cfg_get(cfg, "hot_path_timeouts.liquidity_gate_ms", 100.0)),
        venue_control_gate_ms=float(_cfg_get(cfg, "hot_path_timeouts.venue_control_gate_ms", 30.0)),
        venue_health_gate_ms=float(_cfg_get(cfg, "hot_path_timeouts.venue_health_gate_ms", 50.0)),
        strategy_condition_gate_ms=float(_cfg_get(cfg, "hot_path_timeouts.strategy_condition_gate_ms", 30.0)),
        risk_guard_ms=float(_cfg_get(cfg, "hot_path_timeouts.risk_guard_ms", 50.0)),
        execution_guard_ms=float(_cfg_get(cfg, "hot_path_timeouts.execution_guard_ms", 50.0)),
        total_hot_path_budget_ms=float(_cfg_get(cfg, "hot_path_timeouts.total_hot_path_budget_ms", 300.0)),
    )
