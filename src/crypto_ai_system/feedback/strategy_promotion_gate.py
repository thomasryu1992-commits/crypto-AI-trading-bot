from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Mapping


@dataclass(frozen=True)
class PromotionDecision:
    status: str
    strategy_id: str
    strategy_version: str
    decision: str
    approved_live: bool
    limited_live_allowed: bool
    reasons: list[str] = field(default_factory=list)
    evidence_summary: dict[str, Any] = field(default_factory=dict)
    auto_live_apply: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def evaluate_promotion_candidate(
    candidate: Mapping[str, Any],
    backtest_evidence: Mapping[str, Any] | None = None,
    forward_evidence: Mapping[str, Any] | None = None,
    risk_evidence: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    back = dict(backtest_evidence or {})
    fwd = dict(forward_evidence or candidate.get("evidence") or {})
    risk = dict(risk_evidence or {})
    reasons: list[str] = []

    if int(back.get("walk_forward_months") or 0) < 6:
        reasons.append("backtest_walk_forward_less_than_6_months")
    if float(back.get("profit_factor") or fwd.get("profit_factor") or 0) < 1.2:
        reasons.append("profit_factor_below_1_2")
    if float(back.get("expectancy") or fwd.get("expectancy") or 0) <= 0:
        reasons.append("expectancy_not_positive")
    if int(fwd.get("observation_count") or 0) < 20:
        reasons.append("forward_observations_less_than_20")
    if int(fwd.get("executable_signal_count") or fwd.get("executed_count") or 0) < 10:
        reasons.append("executable_signals_less_than_10")
    if int(back.get("regime_count") or fwd.get("regime_count") or 0) < 2:
        reasons.append("insufficient_regime_coverage")
    if bool(risk.get("daily_loss_limit_violated")):
        reasons.append("daily_loss_limit_violated")
    if bool(risk.get("reconciliation_mismatch")):
        reasons.append("reconciliation_mismatch")

    if not reasons:
        decision = "approved_live"
        approved = True
        limited = True
    elif all(r not in reasons for r in ["profit_factor_below_1_2", "expectancy_not_positive", "reconciliation_mismatch", "daily_loss_limit_violated"]) and int(fwd.get("observation_count") or 0) >= 20:
        decision = "limited_live_only"
        approved = False
        limited = True
    elif "expectancy_not_positive" in reasons or "profit_factor_below_1_2" in reasons:
        decision = "rejected"
        approved = False
        limited = False
    else:
        decision = "paper_extend"
        approved = False
        limited = False

    return PromotionDecision(
        status="PROMOTION_EVALUATED",
        strategy_id=str(candidate.get("strategy_id") or "UNKNOWN"),
        strategy_version=str(candidate.get("candidate_version") or candidate.get("strategy_version") or "v0.0.0"),
        decision=decision,
        approved_live=approved,
        limited_live_allowed=limited,
        reasons=reasons,
        evidence_summary={"backtest": back, "forward": fwd, "risk": risk},
        auto_live_apply=False,
    ).to_dict()
