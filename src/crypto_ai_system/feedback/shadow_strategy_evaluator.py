from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Mapping


@dataclass(frozen=True)
class ShadowEvaluationResult:
    status: str
    live_strategy_id: str
    candidate_id: str
    live_expectancy: float
    candidate_expectancy: float
    improvement_r: float
    recommendation: str
    auto_live_apply: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def evaluate_shadow_candidate(live_performance: Mapping[str, Any], candidate_performance: Mapping[str, Any]) -> dict[str, Any]:
    live_exp = float(live_performance.get("expectancy") or 0.0)
    cand_exp = float(candidate_performance.get("expectancy") or 0.0)
    improvement = cand_exp - live_exp
    if candidate_performance.get("observation_count", 0) < 20:
        rec = "continue_paper"
    elif improvement > 0 and float(candidate_performance.get("profit_factor") or 0) >= 1.2:
        rec = "promote_to_shadow_review"
    else:
        rec = "keep_candidate_testing"
    return ShadowEvaluationResult(
        status="SHADOW_EVALUATED",
        live_strategy_id=str(live_performance.get("strategy_id") or "UNKNOWN"),
        candidate_id=str(candidate_performance.get("candidate_id") or candidate_performance.get("strategy_id") or "UNKNOWN_CANDIDATE"),
        live_expectancy=live_exp,
        candidate_expectancy=cand_exp,
        improvement_r=improvement,
        recommendation=rec,
    ).to_dict()
