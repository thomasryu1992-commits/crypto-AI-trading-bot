from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from statistics import mean
from typing import Any, Iterable, Mapping

from .label_generator import generate_labels


@dataclass(frozen=True)
class StrategyPerformance:
    strategy_id: str
    strategy_version: str
    side: str
    observation_count: int
    executed_count: int
    blocked_count: int
    reduced_count: int
    win_count: int
    loss_count: int
    total_net_r: float
    avg_net_r: float
    expectancy: float
    profit_factor: float
    max_drawdown_r: float
    false_block_count: int
    loss_avoided_count: int
    timeout_count: int
    candidate_action: str
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            text = line.strip()
            if text:
                rows.append(json.loads(text))
    return rows


def _key(row: Mapping[str, Any]) -> tuple[str, str, str]:
    return (
        str(row.get("strategy_id") or "UNKNOWN_STRATEGY"),
        str(row.get("strategy_version") or "v0.0.0"),
        str(row.get("side") or "UNKNOWN"),
    )


def _float(value: Any, default: float = 0.0) -> float:
    try:
        if value in (None, ""):
            return default
        return float(value)
    except Exception:
        return default


def _max_drawdown(values: list[float]) -> float:
    equity = 0.0
    peak = 0.0
    max_dd = 0.0
    for value in values:
        equity += value
        peak = max(peak, equity)
        max_dd = min(max_dd, equity - peak)
    return max_dd


def evaluate_strategy_performance(
    signals: Iterable[Mapping[str, Any]] = (),
    decisions: Iterable[Mapping[str, Any]] = (),
    executions: Iterable[Mapping[str, Any]] = (),
    outcomes: Iterable[Mapping[str, Any]] = (),
    missed: Iterable[Mapping[str, Any]] = (),
) -> dict[str, Any]:
    labels = generate_labels(outcomes=outcomes, missed_trades=missed)
    grouped: dict[tuple[str, str, str], list[dict[str, Any]]] = {}
    for label in labels:
        grouped.setdefault(_key(label), []).append(label)
    for signal in signals:
        grouped.setdefault(_key(signal), [])

    decision_rows = list(decisions)
    performances: list[StrategyPerformance] = []
    for key, rows in sorted(grouped.items()):
        strategy_id, strategy_version, side = key
        rs = [_float(r.get("net_r"), 0.0) for r in rows if r.get("net_r") is not None]
        wins = [r for r in rs if r > 0]
        losses = [r for r in rs if r < 0]
        gross_profit = sum(wins)
        gross_loss = abs(sum(losses))
        pf = gross_profit / gross_loss if gross_loss > 0 else (999.0 if gross_profit > 0 else 0.0)
        matching_decisions = [d for d in decision_rows if (str(d.get("strategy_id") or "UNKNOWN_STRATEGY"), str(d.get("strategy_version") or "v0.0.0"), str(d.get("side") or "UNKNOWN")) == key]
        reduced = len([d for d in matching_decisions if d.get("decision_type") == "REDUCED_SIZE"])
        blocked = len([d for d in matching_decisions if str(d.get("decision_type") or "").startswith("BLOCKED")])
        executed = len([d for d in matching_decisions if d.get("decision_type") == "EXECUTED"])
        false_blocks = len([r for r in rows if r.get("false_block")])
        loss_avoided = len([r for r in rows if r.get("loss_avoided")])
        timeouts = len([r for r in rows if r.get("timeout")])
        obs = max(len(rows), len(matching_decisions))
        expectancy = mean(rs) if rs else 0.0
        notes: list[str] = []
        if obs < 20:
            action = "paper_extend"
            notes.append("insufficient_forward_observations")
        elif expectancy <= 0:
            action = "rejected"
            notes.append("non_positive_expectancy")
        elif pf < 1.2:
            action = "paper_extend"
            notes.append("profit_factor_below_threshold")
        else:
            action = "candidate_created"
            notes.append("eligible_for_promotion_review")
        performances.append(
            StrategyPerformance(
                strategy_id=strategy_id,
                strategy_version=strategy_version,
                side=side,
                observation_count=obs,
                executed_count=executed,
                blocked_count=blocked,
                reduced_count=reduced,
                win_count=len(wins),
                loss_count=len(losses),
                total_net_r=sum(rs),
                avg_net_r=expectancy,
                expectancy=expectancy,
                profit_factor=pf,
                max_drawdown_r=_max_drawdown(rs),
                false_block_count=false_blocks,
                loss_avoided_count=loss_avoided,
                timeout_count=timeouts,
                candidate_action=action,
                notes=notes,
            )
        )
    return {
        "status": "FEEDBACK_EVALUATED",
        "performance_count": len(performances),
        "performances": [p.to_dict() for p in performances],
        "label_count": len(labels),
        "execution_observation_count": len(list(executions)),
    }


def generate_strategy_update_candidates(report: Mapping[str, Any]) -> list[dict[str, Any]]:
    candidates: list[dict[str, Any]] = []
    for perf in report.get("performances") or []:
        if perf.get("candidate_action") in {"candidate_created", "paper_extend"}:
            candidates.append(
                {
                    "candidate_id": f"{perf.get('strategy_id')}_{perf.get('strategy_version')}_candidate",
                    "strategy_id": perf.get("strategy_id"),
                    "base_version": perf.get("strategy_version"),
                    "candidate_version": _next_version(str(perf.get("strategy_version") or "v0.0.0")),
                    "status": "candidate_created",
                    "reason": perf.get("notes") or [],
                    "evidence": perf,
                    "auto_live_apply": False,
                }
            )
    return candidates


def _next_version(version: str) -> str:
    raw = version.lstrip("v")
    parts = raw.split(".")
    try:
        while len(parts) < 3:
            parts.append("0")
        parts[-1] = str(int(parts[-1]) + 1)
        return "v" + ".".join(parts[:3])
    except Exception:
        return version + ".candidate"


def evaluate_from_store_dir(store_dir: str | Path = "data/stores") -> dict[str, Any]:
    root = Path(store_dir)
    return evaluate_strategy_performance(
        signals=_read_jsonl(root / "signal_store.jsonl"),
        decisions=_read_jsonl(root / "decision_store.jsonl"),
        executions=_read_jsonl(root / "execution_store.jsonl"),
        outcomes=_read_jsonl(root / "outcome_store.jsonl"),
        missed=_read_jsonl(root / "missed_trade_store.jsonl"),
    )
