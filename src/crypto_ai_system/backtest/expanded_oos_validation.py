from __future__ import annotations

import csv
import hashlib
import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, List

from crypto_ai_system.backtest.candidate_parameter_sensitivity import execute_candidate_parameter_sensitivity
from crypto_ai_system.backtest.strategy_matrix_execution import (
    MAX_HOLD_BARS,
    MIN_TRADE_COUNT_BY_TIMEFRAME,
    _compute_metrics,
    _load_price_frame,
    _permission_gate_allows,
    _price_structure_signal,
    _simulate_trade,
)

STEP207_STATUS_OK = "STEP207_V5_EXPANDED_OOS_VALIDATION_OK"
STEP207_VALIDATION_OK = "STEP207_V5_EXPANDED_OOS_VALIDATION_VALIDATION_OK"

CANDIDATE_LIMIT = 6
OOS_WINDOWS = [0.50, 0.60, 0.70, 0.80]
REGIME_BUCKETS = ["trend_up", "trend_down", "high_volatility", "low_volatility"]
MIN_WINDOW_PASS_RATE = 0.50
MIN_REGIME_PASS_RATE = 0.40
MIN_OOS_EXPECTANCY_R = 0.0
MIN_OOS_PROFIT_FACTOR = 1.0
MAX_OOS_DRAWDOWN_ABS_PCT = 24.0


@dataclass
class OOSWindowResult:
    candidate_rank: int
    comparison_group: str
    timeframe: str
    rr: float
    side: str
    permission_mode: str
    oos_start_ratio: float
    total_trades: int
    expectancy_r: float
    profit_factor: float
    max_drawdown_pct: float
    win_rate: float
    average_r: float
    mfe_r: float
    mae_r: float
    pass_window: bool
    blockers: List[str]

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class RegimeValidationResult:
    candidate_rank: int
    comparison_group: str
    timeframe: str
    rr: float
    side: str
    permission_mode: str
    regime: str
    total_trades: int
    expectancy_r: float
    profit_factor: float
    max_drawdown_pct: float
    win_rate: float
    pass_regime: bool
    blockers: List[str]

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ExpandedOOSCandidateSummary:
    candidate_rank: int
    comparison_group: str
    timeframe: str
    rr: float
    side: str
    permission_mode: str
    oos_window_count: int
    oos_window_pass_count: int
    oos_window_pass_rate: float
    regime_count: int
    regime_pass_count: int
    regime_pass_rate: float
    expectancy_mean_r: float
    expectancy_worst_r: float
    profit_factor_mean: float
    max_drawdown_worst_pct: float
    total_oos_trades: int
    expanded_oos_score: float
    expanded_oos_status: str
    blockers: List[str]
    recommendation: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class Step207ExpandedOOSValidationResult:
    status: str
    root: str
    source_step206_result_path: str
    evaluated_candidate_count: int
    oos_window_result_count: int
    regime_result_count: int
    expanded_review_candidate_count: int
    expanded_watchlist_candidate_count: int
    expanded_blocked_candidate_count: int
    oos_windows: List[float]
    regime_buckets: List[str]
    window_json_path: str
    regime_json_path: str
    summary_csv_path: str
    summary_json_path: str
    markdown_report_path: str
    latest_result_path: str
    expanded_oos_execution_performed: bool
    auto_strategy_promotion: bool
    external_api_call_performed: bool
    live_order_executed: bool
    real_adapter_call_performed: bool
    telegram_real_send: bool
    production_cutover_executable: bool
    live_mode_enable_allowed: bool
    top_summaries: List[Dict[str, Any]]
    blocker_summary: Dict[str, int]
    timestamp_utc: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    result_sha256: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class Step207ValidationResult:
    status: str
    result_path: str
    result_hash_valid: bool
    source_step206_present: bool
    window_json_exists: bool
    regime_json_exists: bool
    summary_csv_exists: bool
    summary_json_exists: bool
    markdown_report_exists: bool
    evaluated_candidates_present: bool
    has_multiple_oos_windows: bool
    has_regime_results: bool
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


def _load_json(path: Path) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _result_hash_payload(result: Step207ExpandedOOSValidationResult) -> Dict[str, Any]:
    payload = result.to_dict()
    payload.pop("result_sha256", None)
    return payload


def _load_candidates(root: Path, limit: int = CANDIDATE_LIMIT) -> List[Dict[str, Any]]:
    step206_path = root / "storage/latest/step206_candidate_parameter_sensitivity_latest.json"
    if not step206_path.exists():
        execute_candidate_parameter_sensitivity(root, write_output=True)
    step206 = _load_json(step206_path)
    summary_path = Path(step206.get("summary_json_path", ""))
    summaries: List[Dict[str, Any]] = []
    if summary_path.exists():
        summaries = _load_json(summary_path).get("sensitivity_summaries", [])
    if not summaries:
        summaries = step206.get("top_summaries", [])
    robust = [x for x in summaries if x.get("sensitivity_status") == "PARAMETER_ROBUST_REVIEW_ONLY"]
    if len(robust) < limit:
        robust.extend([x for x in summaries if x.get("sensitivity_status") != "PARAMETER_ROBUST_REVIEW_ONLY"])
    return robust[:limit]


def _metrics_for_slice(root: Path, *, timeframe: str, rr: float, side: str, permission_mode: str, start_ratio: float, end_ratio: float = 1.0, regime: str | None = None) -> Dict[str, Any]:
    df = _load_price_frame(root, timeframe)
    if len(df) < 80:
        raise ValueError(f"insufficient price rows for {timeframe}: {len(df)}")
    start_idx = max(30, min(len(df) - 20, int(len(df) * start_ratio)))
    end_idx = max(start_idx + 20, min(len(df), int(len(df) * end_ratio)))
    warmup = min(30, start_idx)
    seg = df.iloc[start_idx - warmup : end_idx].reset_index(drop=True)
    entry_start = min(warmup, len(seg) - 3)
    max_hold = MAX_HOLD_BARS.get(timeframe, 48)
    trades: List[Dict[str, Any]] = []
    for i in range(entry_start, len(seg) - 2):
        row = seg.iloc[i]
        if regime and not _row_matches_regime(row, regime):
            continue
        if not _price_structure_signal(row, side):
            continue
        if permission_mode == "research_signal_v2_permission_gate" and not _permission_gate_allows(row, side):
            continue
        trade = _simulate_trade(seg, i, side, rr, max_hold)
        if trade:
            trades.append(trade)
    exp = SimpleNamespace(
        experiment_id=f"expanded_oos_{timeframe}_{rr}_{side}_{permission_mode}_{start_ratio}_{regime or 'all'}",
        comparison_group=f"{timeframe}_RR{rr}_{side}",
        timeframe=timeframe,
        rr=rr,
        side=side,
        permission_mode=permission_mode,
    )
    metrics = _compute_metrics(trades, seg, exp).to_dict()
    metrics["price_rows"] = len(seg)
    metrics["oos_start_ratio"] = start_ratio
    metrics["regime"] = regime or "all"
    return metrics


def _row_matches_regime(row: Any, regime: str) -> bool:
    # Use available engineered fields when present; otherwise derive from close/sma/volatility columns gracefully.
    close = float(row.get("close", 0.0)) if hasattr(row, "get") else float(getattr(row, "close", 0.0))
    sma = float(row.get("sma_20", row.get("sma20", close))) if hasattr(row, "get") else close
    vol = float(row.get("volatility_20", row.get("atr_pct", 0.0))) if hasattr(row, "get") else 0.0
    # Fallback volatility approximation from return_abs/volume if columns exist.
    if vol == 0.0 and hasattr(row, "get"):
        vol = abs(float(row.get("return_pct", row.get("price_change_pct", 0.0))))
    if regime == "trend_up":
        return close >= sma
    if regime == "trend_down":
        return close < sma
    if regime == "high_volatility":
        return vol >= 0.003
    if regime == "low_volatility":
        return vol < 0.003
    return True


def _blockers(metrics: Dict[str, Any], timeframe: str, *, prefix: str) -> List[str]:
    blockers: List[str] = []
    min_trades = max(3, int(MIN_TRADE_COUNT_BY_TIMEFRAME.get(timeframe, 8) * 0.2))
    if int(metrics.get("total_trades", 0)) < min_trades:
        blockers.append(f"{prefix}_TRADE_COUNT_TOO_LOW")
    if float(metrics.get("expectancy_r", 0.0)) < MIN_OOS_EXPECTANCY_R:
        blockers.append(f"{prefix}_EXPECTANCY_BELOW_ZERO")
    if float(metrics.get("profit_factor", 0.0)) < MIN_OOS_PROFIT_FACTOR:
        blockers.append(f"{prefix}_PROFIT_FACTOR_BELOW_ONE")
    if abs(float(metrics.get("max_drawdown_pct", 0.0))) > MAX_OOS_DRAWDOWN_ABS_PCT:
        blockers.append(f"{prefix}_DRAWDOWN_ABOVE_LIMIT")
    return blockers


def _blocker_summary(rows: List[ExpandedOOSCandidateSummary]) -> Dict[str, int]:
    summary: Dict[str, int] = {}
    for row in rows:
        if not row.blockers:
            summary["NO_BLOCKER"] = summary.get("NO_BLOCKER", 0) + 1
        for blocker in row.blockers:
            summary[blocker] = summary.get(blocker, 0) + 1
    return dict(sorted(summary.items()))


def _write_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = list(rows[0].keys()) if rows else ["candidate_rank", "comparison_group", "expanded_oos_status"]
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            out = dict(row)
            out["blockers"] = "|".join(out.get("blockers", []))
            writer.writerow(out)


def _render_markdown(result: Step207ExpandedOOSValidationResult, summaries: List[ExpandedOOSCandidateSummary]) -> str:
    lines = [
        "# Step207 v5 Expanded Out-of-Sample Validation",
        "",
        "## Status",
        f"- Status: `{result.status}`",
        f"- Evaluated candidates: {result.evaluated_candidate_count}",
        f"- OOS window results: {result.oos_window_result_count}",
        f"- Regime results: {result.regime_result_count}",
        f"- Review candidates: {result.expanded_review_candidate_count}",
        f"- Watchlist candidates: {result.expanded_watchlist_candidate_count}",
        f"- Blocked candidates: {result.expanded_blocked_candidate_count}",
        f"- Auto strategy promotion: {result.auto_strategy_promotion}",
        f"- Live order executed: {result.live_order_executed}",
        "",
        "## Expanded OOS design",
        f"- OOS start ratios: {', '.join(str(x) for x in result.oos_windows)}",
        f"- Regime buckets: {', '.join(result.regime_buckets)}",
        "",
        "## Candidate summaries",
    ]
    for row in summaries:
        blockers = ", ".join(row.blockers) if row.blockers else "none"
        lines.append(
            f"- #{row.candidate_rank} `{row.comparison_group}` {row.expanded_oos_status}: "
            f"window_pass={row.oos_window_pass_rate:.2f}, regime_pass={row.regime_pass_rate:.2f}, "
            f"worst_exp={row.expectancy_worst_r:.4f}, worst_dd={row.max_drawdown_worst_pct:.2f}, "
            f"score={row.expanded_oos_score:.2f}, blockers={blockers}"
        )
    lines.extend(["", "## Policy", "- Expanded OOS review candidates are not auto-promoted.", "- Strategies must still pass paper trading and risk review before live cutover.", "- No external API calls, live adapter calls, Telegram real sends, or live order execution are performed.", ""])
    return "\n".join(lines)


def execute_expanded_oos_validation(root: str | Path, *, write_output: bool = True, candidate_limit: int = CANDIDATE_LIMIT) -> Step207ExpandedOOSValidationResult:
    root_path = Path(root).resolve()
    step206_path = root_path / "storage/latest/step206_candidate_parameter_sensitivity_latest.json"
    candidates = _load_candidates(root_path, candidate_limit)
    window_results: List[OOSWindowResult] = []
    regime_results: List[RegimeValidationResult] = []
    summaries: List[ExpandedOOSCandidateSummary] = []

    for idx, candidate in enumerate(candidates, start=1):
        rank = int(candidate.get("candidate_rank", candidate.get("rank", idx)))
        timeframe = str(candidate.get("timeframe"))
        rr = float(candidate.get("base_rr", candidate.get("rr", 2.0)))
        side = str(candidate.get("side"))
        permission_mode = str(candidate.get("permission_mode", candidate.get("preferred_mode", "price_structure_only")))
        group = str(candidate.get("comparison_group", f"{timeframe}_RR{rr}_{side}"))
        c_window: List[OOSWindowResult] = []
        c_regime: List[RegimeValidationResult] = []

        for start in OOS_WINDOWS:
            metrics = _metrics_for_slice(root_path, timeframe=timeframe, rr=rr, side=side, permission_mode=permission_mode, start_ratio=start)
            blockers = _blockers(metrics, timeframe, prefix="OOS_WINDOW")
            row = OOSWindowResult(rank, group, timeframe, rr, side, permission_mode, start, int(metrics.get("total_trades", 0)), float(metrics.get("expectancy_r", 0.0)), float(metrics.get("profit_factor", 0.0)), float(metrics.get("max_drawdown_pct", 0.0)), float(metrics.get("win_rate", 0.0)), float(metrics.get("average_r", 0.0)), float(metrics.get("mfe_r", 0.0)), float(metrics.get("mae_r", 0.0)), not blockers, blockers)
            window_results.append(row)
            c_window.append(row)

        for regime in REGIME_BUCKETS:
            metrics = _metrics_for_slice(root_path, timeframe=timeframe, rr=rr, side=side, permission_mode=permission_mode, start_ratio=0.50, regime=regime)
            blockers = _blockers(metrics, timeframe, prefix=f"REGIME_{regime.upper()}")
            row = RegimeValidationResult(rank, group, timeframe, rr, side, permission_mode, regime, int(metrics.get("total_trades", 0)), float(metrics.get("expectancy_r", 0.0)), float(metrics.get("profit_factor", 0.0)), float(metrics.get("max_drawdown_pct", 0.0)), float(metrics.get("win_rate", 0.0)), not blockers, blockers)
            regime_results.append(row)
            c_regime.append(row)

        window_pass = sum(1 for r in c_window if r.pass_window)
        regime_pass = sum(1 for r in c_regime if r.pass_regime)
        all_exp = [r.expectancy_r for r in c_window] + [r.expectancy_r for r in c_regime]
        all_pf = [r.profit_factor for r in c_window] + [r.profit_factor for r in c_regime]
        all_dd = [abs(r.max_drawdown_pct) for r in c_window] + [abs(r.max_drawdown_pct) for r in c_regime]
        blockers: List[str] = []
        window_rate = window_pass / len(c_window) if c_window else 0.0
        regime_rate = regime_pass / len(c_regime) if c_regime else 0.0
        if window_rate < MIN_WINDOW_PASS_RATE:
            blockers.append("EXPANDED_OOS_WINDOW_PASS_RATE_TOO_LOW")
        if regime_rate < MIN_REGIME_PASS_RATE:
            blockers.append("REGIME_PASS_RATE_TOO_LOW")
        if min(all_exp or [0.0]) < -0.25:
            blockers.append("WORST_CASE_EXPECTANCY_TOO_NEGATIVE")
        if max(all_dd or [0.0]) > MAX_OOS_DRAWDOWN_ABS_PCT:
            blockers.append("WORST_CASE_DRAWDOWN_TOO_HIGH")
        if sum(r.total_trades for r in c_window) < max(6, len(c_window) * 2):
            blockers.append("EXPANDED_OOS_AGGREGATE_TRADE_COUNT_TOO_LOW")
        exp_mean = sum(all_exp) / len(all_exp) if all_exp else 0.0
        pf_mean = sum(all_pf) / len(all_pf) if all_pf else 0.0
        worst_exp = min(all_exp) if all_exp else 0.0
        worst_dd = max(all_dd) if all_dd else 0.0
        score = round((window_rate * 35.0) + (regime_rate * 30.0) + (exp_mean * 80.0) + min(pf_mean, 4.0) * 6.0 - worst_dd * 0.7 - len(blockers) * 12.0, 6)
        if not blockers and score > 20:
            status = "EXPANDED_OOS_REVIEW_ONLY"
            rec = "Candidate is comparatively stable across expanded OOS windows and regimes; proceed to paper trading, not auto-promotion."
        elif len(blockers) <= 2 and score > -5:
            status = "EXPANDED_OOS_WATCHLIST"
            rec = "Candidate needs stricter paper-trading observation or parameter simplification."
        else:
            status = "EXPANDED_OOS_BLOCKED"
            rec = "Do not promote; expanded OOS/regime behavior is insufficient."
        summaries.append(ExpandedOOSCandidateSummary(rank, group, timeframe, rr, side, permission_mode, len(c_window), window_pass, float(window_rate), len(c_regime), regime_pass, float(regime_rate), float(exp_mean), float(worst_exp), float(pf_mean), float(worst_dd), sum(r.total_trades for r in c_window), float(score), status, blockers, rec))

    summaries.sort(key=lambda x: (x.expanded_oos_status == "EXPANDED_OOS_REVIEW_ONLY", x.expanded_oos_score), reverse=True)
    window_json = root_path / "data/reports/step207_expanded_oos_window_results.json"
    regime_json = root_path / "data/reports/step207_expanded_oos_regime_results.json"
    summary_json = root_path / "data/reports/step207_expanded_oos_summary.json"
    summary_csv = root_path / "data/reports/step207_expanded_oos_summary.csv"
    markdown = root_path / "data/reports/step207_expanded_oos_validation_report.md"
    latest = root_path / "storage/latest/step207_expanded_oos_validation_latest.json"

    result = Step207ExpandedOOSValidationResult(
        status=STEP207_STATUS_OK,
        root=str(root_path),
        source_step206_result_path=str(step206_path),
        evaluated_candidate_count=len(candidates),
        oos_window_result_count=len(window_results),
        regime_result_count=len(regime_results),
        expanded_review_candidate_count=sum(1 for s in summaries if s.expanded_oos_status == "EXPANDED_OOS_REVIEW_ONLY"),
        expanded_watchlist_candidate_count=sum(1 for s in summaries if s.expanded_oos_status == "EXPANDED_OOS_WATCHLIST"),
        expanded_blocked_candidate_count=sum(1 for s in summaries if s.expanded_oos_status == "EXPANDED_OOS_BLOCKED"),
        oos_windows=OOS_WINDOWS,
        regime_buckets=REGIME_BUCKETS,
        window_json_path=str(window_json),
        regime_json_path=str(regime_json),
        summary_csv_path=str(summary_csv),
        summary_json_path=str(summary_json),
        markdown_report_path=str(markdown),
        latest_result_path=str(latest),
        expanded_oos_execution_performed=True,
        auto_strategy_promotion=False,
        external_api_call_performed=False,
        live_order_executed=False,
        real_adapter_call_performed=False,
        telegram_real_send=False,
        production_cutover_executable=False,
        live_mode_enable_allowed=False,
        top_summaries=[s.to_dict() for s in summaries[:10]],
        blocker_summary=_blocker_summary(summaries),
    )
    result.result_sha256 = _sha256_text(_canonical_json(_result_hash_payload(result)))

    if write_output:
        _write_json(window_json, {"window_results": [r.to_dict() for r in window_results]})
        _write_json(regime_json, {"regime_results": [r.to_dict() for r in regime_results]})
        _write_json(summary_json, {"expanded_oos_summaries": [s.to_dict() for s in summaries]})
        _write_csv(summary_csv, [s.to_dict() for s in summaries])
        markdown.parent.mkdir(parents=True, exist_ok=True)
        markdown.write_text(_render_markdown(result, summaries), encoding="utf-8")
        _write_json(latest, result.to_dict())
    return result


def validate_expanded_oos_validation(root: str | Path) -> Step207ValidationResult:
    root_path = Path(root).resolve()
    result_path = root_path / "storage/latest/step207_expanded_oos_validation_latest.json"
    if not result_path.exists():
        execute_expanded_oos_validation(root_path, write_output=True)
    payload = _load_json(result_path)
    expected = payload.get("result_sha256", "")
    actual = _sha256_text(_canonical_json({k: v for k, v in payload.items() if k != "result_sha256"}))
    failures: List[str] = []
    checks = {
        "result_hash_valid": bool(expected) and expected == actual,
        "source_step206_present": Path(payload.get("source_step206_result_path", "")).exists(),
        "window_json_exists": Path(payload.get("window_json_path", "")).exists(),
        "regime_json_exists": Path(payload.get("regime_json_path", "")).exists(),
        "summary_csv_exists": Path(payload.get("summary_csv_path", "")).exists(),
        "summary_json_exists": Path(payload.get("summary_json_path", "")).exists(),
        "markdown_report_exists": Path(payload.get("markdown_report_path", "")).exists(),
        "evaluated_candidates_present": int(payload.get("evaluated_candidate_count", 0)) > 0,
        "has_multiple_oos_windows": int(payload.get("oos_window_result_count", 0)) >= int(payload.get("evaluated_candidate_count", 0)) * 3,
        "has_regime_results": int(payload.get("regime_result_count", 0)) >= int(payload.get("evaluated_candidate_count", 0)) * 2,
        "no_auto_promotion": payload.get("auto_strategy_promotion") is False,
        "no_external_api_calls": payload.get("external_api_call_performed") is False,
        "no_live_side_effects": payload.get("live_order_executed") is False and payload.get("real_adapter_call_performed") is False and payload.get("telegram_real_send") is False,
    }
    for name, ok in checks.items():
        if not ok:
            failures.append(name)
    return Step207ValidationResult(
        status=STEP207_VALIDATION_OK if not failures else "STEP207_V5_EXPANDED_OOS_VALIDATION_FAILED",
        result_path=str(result_path),
        result_hash_valid=checks["result_hash_valid"],
        source_step206_present=checks["source_step206_present"],
        window_json_exists=checks["window_json_exists"],
        regime_json_exists=checks["regime_json_exists"],
        summary_csv_exists=checks["summary_csv_exists"],
        summary_json_exists=checks["summary_json_exists"],
        markdown_report_exists=checks["markdown_report_exists"],
        evaluated_candidates_present=checks["evaluated_candidates_present"],
        has_multiple_oos_windows=checks["has_multiple_oos_windows"],
        has_regime_results=checks["has_regime_results"],
        no_auto_promotion=checks["no_auto_promotion"],
        no_external_api_calls=checks["no_external_api_calls"],
        no_live_side_effects=checks["no_live_side_effects"],
        blocking_failure_count=len(failures),
        blocking_failures=failures,
    )
