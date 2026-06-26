from __future__ import annotations

import csv
import hashlib
import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Tuple

STEP204_STATUS_OK = "STEP204_V5_BACKTEST_RESULT_RANKING_OK"
STEP204_VALIDATION_OK = "STEP204_V5_BACKTEST_RESULT_RANKING_VALIDATION_OK"

MIN_TRADES_BY_TIMEFRAME = {"15m": 20, "1h": 12, "4h": 8}
MIN_EXPECTANCY_R = 0.02
MIN_PROFIT_FACTOR = 1.05
MAX_DRAWDOWN_ABS_PCT = 18.0
MIN_TRADE_RETENTION = 0.10
MAX_TRADE_RETENTION = 0.90
MIN_GATE_DELTA_R_FOR_ADVANTAGE = 0.01
MIN_DRAWDOWN_IMPROVEMENT_PCT = 1.0


@dataclass
class RankedStrategyCandidate:
    rank: int
    comparison_group: str
    timeframe: str
    rr: float
    side: str
    preferred_mode: str
    promotion_status: str
    promotion_blockers: List[str]
    candidate_score: float
    gate_advantage_score: float
    price_expectancy_r: float
    gate_expectancy_r: float
    expectancy_delta_r: float
    price_profit_factor: float
    gate_profit_factor: float
    selected_profit_factor: float
    price_max_drawdown_pct: float
    gate_max_drawdown_pct: float
    selected_max_drawdown_pct: float
    drawdown_delta_pct: float
    price_total_trades: int
    gate_total_trades: int
    selected_total_trades: int
    gate_trade_retention: float
    selected_win_rate: float
    selected_average_r: float
    selected_mfe_r: float
    selected_mae_r: float
    conclusion: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class Step204BacktestRankingResult:
    status: str
    root: str
    source_step203_result_path: str
    source_metrics_path: str
    source_comparisons_path: str
    ranked_candidate_count: int
    promotion_candidate_count: int
    watchlist_candidate_count: int
    blocked_candidate_count: int
    top_candidate_count: int
    top_candidates: List[Dict[str, Any]]
    blocker_summary: Dict[str, int]
    ranking_csv_path: str
    ranking_json_path: str
    markdown_report_path: str
    latest_result_path: str
    backtest_execution_performed: bool
    ranking_execution_performed: bool
    external_api_call_performed: bool
    live_order_executed: bool
    real_adapter_call_performed: bool
    telegram_real_send: bool
    production_cutover_executable: bool
    live_mode_enable_allowed: bool
    timestamp_utc: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    result_sha256: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class Step204ValidationResult:
    status: str
    result_path: str
    result_hash_valid: bool
    source_step203_present: bool
    ranking_csv_exists: bool
    ranking_json_exists: bool
    markdown_report_exists: bool
    has_24_ranked_candidates: bool
    has_candidate_statuses: bool
    has_blocker_summary: bool
    no_auto_promotion: bool
    no_external_api_calls: bool
    no_live_side_effects: bool
    blocking_failure_count: int
    blocking_failures: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True), encoding="utf-8")


def _result_hash_payload(result: Step204BacktestRankingResult) -> Dict[str, Any]:
    payload = result.to_dict()
    payload.pop("result_sha256", None)
    return payload


def _load_json(path: Path) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _index_metrics(metrics_payload: Iterable[Dict[str, Any]]) -> Dict[Tuple[str, str], Dict[str, Any]]:
    indexed: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for item in metrics_payload:
        indexed[(str(item.get("comparison_group")), str(item.get("permission_mode")))] = item
    return indexed


def _float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _int(value: Any, default: int = 0) -> int:
    try:
        if value is None:
            return default
        return int(value)
    except (TypeError, ValueError):
        return default


def _selected_metrics(price: Dict[str, Any], gate: Dict[str, Any], preferred_mode: str) -> Dict[str, Any]:
    return gate if preferred_mode == "research_signal_v2_permission_gate" else price


def _blockers_for_candidate(comparison: Dict[str, Any], price: Dict[str, Any], gate: Dict[str, Any], selected: Dict[str, Any]) -> List[str]:
    blockers: List[str] = []
    timeframe = str(comparison.get("timeframe", selected.get("timeframe", "")))
    min_trades = MIN_TRADES_BY_TIMEFRAME.get(timeframe, 8)
    selected_trades = _int(selected.get("total_trades"))
    selected_expectancy = _float(selected.get("expectancy_r"))
    selected_profit_factor = _float(selected.get("profit_factor"))
    selected_drawdown_abs = abs(_float(selected.get("max_drawdown_pct")))
    gate_retention = _float(comparison.get("permission_gate_trade_retention"))
    preferred_mode = str(comparison.get("preferred_mode"))
    exp_delta = _float(comparison.get("expectancy_delta_r"))
    drawdown_delta = _float(comparison.get("drawdown_delta_pct"))

    if selected_trades < min_trades:
        blockers.append("LOW_TRADE_COUNT")
    if selected_expectancy < MIN_EXPECTANCY_R:
        blockers.append("EXPECTANCY_BELOW_THRESHOLD")
    if selected_profit_factor < MIN_PROFIT_FACTOR:
        blockers.append("PROFIT_FACTOR_BELOW_THRESHOLD")
    if selected_drawdown_abs > MAX_DRAWDOWN_ABS_PCT:
        blockers.append("DRAWDOWN_ABOVE_THRESHOLD")
    if preferred_mode == "research_signal_v2_permission_gate":
        if gate_retention < MIN_TRADE_RETENTION:
            blockers.append("PERMISSION_GATE_TOO_RESTRICTIVE")
        if gate_retention > MAX_TRADE_RETENTION:
            blockers.append("PERMISSION_GATE_TOO_WEAK")
        if exp_delta < MIN_GATE_DELTA_R_FOR_ADVANTAGE and drawdown_delta < MIN_DRAWDOWN_IMPROVEMENT_PCT:
            blockers.append("PERMISSION_GATE_ADVANTAGE_NOT_SIGNIFICANT")
    else:
        if _float(gate.get("expectancy_r")) < _float(price.get("expectancy_r")):
            blockers.append("RESEARCH_SIGNAL_GATE_UNDERPERFORMED")
    return blockers


def _candidate_score(comparison: Dict[str, Any], selected: Dict[str, Any], blockers: List[str]) -> Tuple[float, float]:
    expectancy = _float(selected.get("expectancy_r"))
    profit_factor = min(_float(selected.get("profit_factor")), 5.0)
    win_rate = _float(selected.get("win_rate"))
    drawdown_abs = abs(_float(selected.get("max_drawdown_pct")))
    trades = _int(selected.get("total_trades"))
    retention = _float(comparison.get("permission_gate_trade_retention"))
    exp_delta = _float(comparison.get("expectancy_delta_r"))
    drawdown_delta = _float(comparison.get("drawdown_delta_pct"))

    sample_score = min(trades / 50.0, 1.0)
    drawdown_score = max(0.0, 1.0 - drawdown_abs / 30.0)
    gate_advantage = exp_delta * 50.0 + max(drawdown_delta, 0.0) * 0.2 - abs(0.45 - min(max(retention, 0.0), 1.0)) * 0.2
    raw = expectancy * 100.0 + profit_factor * 8.0 + win_rate * 10.0 + sample_score * 8.0 + drawdown_score * 8.0 + gate_advantage
    penalty = len(blockers) * 12.0
    return round(raw - penalty, 6), round(gate_advantage, 6)


def _promotion_status(blockers: List[str], score: float) -> str:
    if not blockers and score >= 20.0:
        return "PROMOTION_CANDIDATE_REVIEW_ONLY"
    if len(blockers) <= 2 and score >= 5.0:
        return "WATCHLIST_NEEDS_REVALIDATION"
    return "PROMOTION_BLOCKED"


def _rank_candidates(comparisons: List[Dict[str, Any]], metrics_index: Dict[Tuple[str, str], Dict[str, Any]]) -> List[RankedStrategyCandidate]:
    candidates: List[RankedStrategyCandidate] = []
    for comp in comparisons:
        group = str(comp.get("comparison_group"))
        price = metrics_index.get((group, "price_structure_only"), {})
        gate = metrics_index.get((group, "research_signal_v2_permission_gate"), {})
        preferred = str(comp.get("preferred_mode", "price_structure_only"))
        selected = _selected_metrics(price, gate, preferred)
        blockers = _blockers_for_candidate(comp, price, gate, selected)
        score, gate_advantage = _candidate_score(comp, selected, blockers)
        candidates.append(
            RankedStrategyCandidate(
                rank=0,
                comparison_group=group,
                timeframe=str(comp.get("timeframe", selected.get("timeframe", ""))),
                rr=_float(comp.get("rr", selected.get("rr"))),
                side=str(comp.get("side", selected.get("side", ""))),
                preferred_mode=preferred,
                promotion_status=_promotion_status(blockers, score),
                promotion_blockers=blockers,
                candidate_score=score,
                gate_advantage_score=gate_advantage,
                price_expectancy_r=_float(price.get("expectancy_r")),
                gate_expectancy_r=_float(gate.get("expectancy_r")),
                expectancy_delta_r=_float(comp.get("expectancy_delta_r")),
                price_profit_factor=_float(price.get("profit_factor")),
                gate_profit_factor=_float(gate.get("profit_factor")),
                selected_profit_factor=_float(selected.get("profit_factor")),
                price_max_drawdown_pct=_float(price.get("max_drawdown_pct")),
                gate_max_drawdown_pct=_float(gate.get("max_drawdown_pct")),
                selected_max_drawdown_pct=_float(selected.get("max_drawdown_pct")),
                drawdown_delta_pct=_float(comp.get("drawdown_delta_pct")),
                price_total_trades=_int(price.get("total_trades")),
                gate_total_trades=_int(gate.get("total_trades")),
                selected_total_trades=_int(selected.get("total_trades")),
                gate_trade_retention=_float(comp.get("permission_gate_trade_retention")),
                selected_win_rate=_float(selected.get("win_rate")),
                selected_average_r=_float(selected.get("average_r")),
                selected_mfe_r=_float(selected.get("mfe_r")),
                selected_mae_r=_float(selected.get("mae_r")),
                conclusion=str(comp.get("conclusion", "")),
            )
        )
    candidates.sort(key=lambda c: (c.promotion_status == "PROMOTION_CANDIDATE_REVIEW_ONLY", c.candidate_score), reverse=True)
    for idx, candidate in enumerate(candidates, start=1):
        candidate.rank = idx
    return candidates


def _blocker_summary(candidates: Iterable[RankedStrategyCandidate]) -> Dict[str, int]:
    summary: Dict[str, int] = {}
    for candidate in candidates:
        if not candidate.promotion_blockers:
            summary["NO_BLOCKER"] = summary.get("NO_BLOCKER", 0) + 1
        for blocker in candidate.promotion_blockers:
            summary[blocker] = summary.get(blocker, 0) + 1
    return dict(sorted(summary.items()))


def _write_ranking_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = list(rows[0].keys()) if rows else ["rank", "comparison_group", "promotion_status"]
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            out = dict(row)
            out["promotion_blockers"] = "|".join(out.get("promotion_blockers", []))
            writer.writerow(out)


def _render_markdown(result: Step204BacktestRankingResult, candidates: List[RankedStrategyCandidate]) -> str:
    lines: List[str] = []
    lines.append("# Step204 v5 Backtest Result Ranking + Promotion Blocker Report")
    lines.append("")
    lines.append("## Status")
    lines.append(f"- Status: `{result.status}`")
    lines.append(f"- Ranked candidates: {result.ranked_candidate_count}")
    lines.append(f"- Promotion candidates: {result.promotion_candidate_count}")
    lines.append(f"- Watchlist candidates: {result.watchlist_candidate_count}")
    lines.append(f"- Blocked candidates: {result.blocked_candidate_count}")
    lines.append(f"- Live order executed: {result.live_order_executed}")
    lines.append("")
    lines.append("## Top candidates")
    for candidate in candidates[:10]:
        blockers = ", ".join(candidate.promotion_blockers) if candidate.promotion_blockers else "none"
        lines.append(
            f"- #{candidate.rank} `{candidate.comparison_group}` {candidate.side} {candidate.timeframe} RR {candidate.rr}: "
            f"{candidate.promotion_status}, score={candidate.candidate_score:.2f}, preferred={candidate.preferred_mode}, blockers={blockers}"
        )
    lines.append("")
    lines.append("## Promotion blocker summary")
    for blocker, count in result.blocker_summary.items():
        lines.append(f"- {blocker}: {count}")
    lines.append("")
    lines.append("## Review policy")
    lines.append("- This report does not promote any strategy automatically.")
    lines.append("- Promotion candidates are review-only and still require walk-forward and paper trading validation.")
    lines.append("- Low trade count, weak expectancy, excessive drawdown, or weak ResearchSignal advantage blocks promotion.")
    lines.append("- No external API, venue adapter, Telegram real send, or live order execution is performed.")
    lines.append("")
    return "\n".join(lines) + "\n"


def execute_backtest_result_ranking(root: str | Path, *, write_output: bool = True) -> Step204BacktestRankingResult:
    root_path = Path(root).resolve()
    step203_result_path = root_path / "storage/latest/step203_strategy_backtest_matrix_result.json"
    if not step203_result_path.exists():
        from crypto_ai_system.backtest.strategy_matrix_execution import execute_strategy_backtest_matrix

        execute_strategy_backtest_matrix(root_path, write_output=True)
    step203_result = _load_json(step203_result_path)
    metrics_path = Path(step203_result.get("metrics_json_path", ""))
    comparisons_path = Path(step203_result.get("comparison_json_path", ""))
    fallback_metrics = root_path / "data/reports/step203_strategy_backtest_matrix_metrics.json"
    fallback_comparisons = root_path / "data/reports/step203_strategy_backtest_matrix_comparisons.json"
    if not metrics_path.exists():
        metrics_path = fallback_metrics
    if not comparisons_path.exists():
        comparisons_path = fallback_comparisons
    if not metrics_path.exists() or not comparisons_path.exists():
        from crypto_ai_system.backtest.strategy_matrix_execution import execute_strategy_backtest_matrix

        execute_strategy_backtest_matrix(root_path, write_output=True)
        step203_result = _load_json(step203_result_path)
        metrics_path = root_path / "data/reports/step203_strategy_backtest_matrix_metrics.json"
        comparisons_path = root_path / "data/reports/step203_strategy_backtest_matrix_comparisons.json"
    metrics_payload = _load_json(metrics_path).get("metrics", [])
    comparisons_payload = _load_json(comparisons_path).get("comparisons", [])
    metrics_index = _index_metrics(metrics_payload)
    ranked = _rank_candidates(comparisons_payload, metrics_index)
    ranked_payload = [item.to_dict() for item in ranked]
    blocker_summary = _blocker_summary(ranked)
    promotion_count = sum(1 for item in ranked if item.promotion_status == "PROMOTION_CANDIDATE_REVIEW_ONLY")
    watchlist_count = sum(1 for item in ranked if item.promotion_status == "WATCHLIST_NEEDS_REVALIDATION")
    blocked_count = sum(1 for item in ranked if item.promotion_status == "PROMOTION_BLOCKED")

    ranking_csv_path = root_path / "data/reports/step204_backtest_result_ranking.csv"
    ranking_json_path = root_path / "data/reports/step204_backtest_result_ranking.json"
    markdown_report_path = root_path / "data/reports/step204_backtest_result_ranking_report.md"
    latest_result_path = root_path / "storage/latest/step204_backtest_result_ranking_latest.json"
    result = Step204BacktestRankingResult(
        status=STEP204_STATUS_OK,
        root=str(root_path),
        source_step203_result_path=str(step203_result_path),
        source_metrics_path=str(metrics_path),
        source_comparisons_path=str(comparisons_path),
        ranked_candidate_count=len(ranked),
        promotion_candidate_count=promotion_count,
        watchlist_candidate_count=watchlist_count,
        blocked_candidate_count=blocked_count,
        top_candidate_count=min(10, len(ranked)),
        top_candidates=ranked_payload[:10],
        blocker_summary=blocker_summary,
        ranking_csv_path=str(ranking_csv_path),
        ranking_json_path=str(ranking_json_path),
        markdown_report_path=str(markdown_report_path),
        latest_result_path=str(latest_result_path),
        backtest_execution_performed=bool(step203_result.get("backtest_execution_performed", False)),
        ranking_execution_performed=True,
        external_api_call_performed=False,
        live_order_executed=False,
        real_adapter_call_performed=False,
        telegram_real_send=False,
        production_cutover_executable=False,
        live_mode_enable_allowed=False,
    )
    result.result_sha256 = _sha256_text(_canonical_json(_result_hash_payload(result)))
    if write_output:
        _write_ranking_csv(ranking_csv_path, ranked_payload)
        _write_json(ranking_json_path, {"ranked_candidates": ranked_payload, "blocker_summary": blocker_summary})
        markdown_report_path.write_text(_render_markdown(result, ranked), encoding="utf-8")
        _write_json(latest_result_path, result.to_dict())
    return result


def validate_backtest_result_ranking(root: str | Path) -> Step204ValidationResult:
    root_path = Path(root).resolve()
    result_path = root_path / "storage/latest/step204_backtest_result_ranking_latest.json"
    failures: List[str] = []
    if not result_path.exists():
        failures.append("missing step204 latest result")
        return Step204ValidationResult(
            status="STEP204_V5_BACKTEST_RESULT_RANKING_VALIDATION_FAILED",
            result_path=str(result_path),
            result_hash_valid=False,
            source_step203_present=False,
            ranking_csv_exists=False,
            ranking_json_exists=False,
            markdown_report_exists=False,
            has_24_ranked_candidates=False,
            has_candidate_statuses=False,
            has_blocker_summary=False,
            no_auto_promotion=False,
            no_external_api_calls=False,
            no_live_side_effects=False,
            blocking_failure_count=1,
            blocking_failures=failures,
        )
    payload = _load_json(result_path)
    given_hash = payload.get("result_sha256", "")
    hash_payload = dict(payload)
    hash_payload.pop("result_sha256", None)
    result_hash_valid = given_hash == _sha256_text(_canonical_json(hash_payload))
    top_candidates = payload.get("top_candidates", [])
    status_set = {item.get("promotion_status") for item in top_candidates}
    blocker_summary = payload.get("blocker_summary", {})
    checks = {
        "source_step203_present": Path(payload.get("source_step203_result_path", "")).exists(),
        "ranking_csv_exists": Path(payload.get("ranking_csv_path", "")).exists(),
        "ranking_json_exists": Path(payload.get("ranking_json_path", "")).exists(),
        "markdown_report_exists": Path(payload.get("markdown_report_path", "")).exists(),
        "has_24_ranked_candidates": payload.get("ranked_candidate_count") == 24,
        "has_candidate_statuses": bool(top_candidates) and all(item.get("promotion_status") for item in top_candidates) and bool(status_set),
        "has_blocker_summary": isinstance(blocker_summary, dict) and len(blocker_summary) >= 1,
        "no_auto_promotion": payload.get("production_cutover_executable") is False and payload.get("live_mode_enable_allowed") is False,
        "no_external_api_calls": payload.get("external_api_call_performed") is False,
        "no_live_side_effects": all(
            payload.get(k) is False
            for k in [
                "live_order_executed",
                "real_adapter_call_performed",
                "telegram_real_send",
                "production_cutover_executable",
                "live_mode_enable_allowed",
            ]
        ),
    }
    if not result_hash_valid:
        failures.append("result hash invalid")
    for name, ok in checks.items():
        if not ok:
            failures.append(name)
    return Step204ValidationResult(
        status=STEP204_VALIDATION_OK if not failures else "STEP204_V5_BACKTEST_RESULT_RANKING_VALIDATION_FAILED",
        result_path=str(result_path),
        result_hash_valid=result_hash_valid,
        blocking_failure_count=len(failures),
        blocking_failures=failures,
        **checks,
    )
