from __future__ import annotations

import csv
import hashlib
import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, Iterable, List, Tuple

from crypto_ai_system.backtest.walk_forward_validation import execute_walk_forward_validation
from crypto_ai_system.backtest.strategy_matrix_execution import (
    MAX_HOLD_BARS,
    MIN_TRADE_COUNT_BY_TIMEFRAME,
    _compute_metrics,
    _load_price_frame,
    _permission_gate_allows,
    _price_structure_signal,
    _simulate_trade,
)

STEP206_STATUS_OK = "STEP206_V5_CANDIDATE_PARAMETER_SENSITIVITY_OK"
STEP206_VALIDATION_OK = "STEP206_V5_CANDIDATE_PARAMETER_SENSITIVITY_VALIDATION_OK"

CANDIDATE_LIMIT = 10
RR_OFFSETS = [-0.5, 0.0, 0.5]
SPLIT_RATIOS = [0.60, 0.70, 0.80]
MIN_PASS_RATE_FOR_REVIEW = 0.50
MAX_EXPECTANCY_STD_R = 0.45
MAX_DRAWDOWN_RANGE_PCT = 20.0
MIN_VARIANT_TRADES = 3
MIN_VARIANT_EXPECTANCY_R = 0.0
MIN_VARIANT_PROFIT_FACTOR = 1.0
MAX_VARIANT_DRAWDOWN_ABS_PCT = 22.0


@dataclass
class SensitivityVariantResult:
    candidate_rank: int
    comparison_group: str
    timeframe: str
    base_rr: float
    tested_rr: float
    split_ratio: float
    side: str
    permission_mode: str
    test_total_trades: int
    test_expectancy_r: float
    test_profit_factor: float
    test_max_drawdown_pct: float
    test_win_rate: float
    test_average_r: float
    test_mfe_r: float
    test_mae_r: float
    pass_variant: bool
    variant_blockers: List[str]

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class CandidateSensitivitySummary:
    candidate_rank: int
    comparison_group: str
    timeframe: str
    side: str
    permission_mode: str
    base_rr: float
    tested_variant_count: int
    passed_variant_count: int
    pass_rate: float
    expectancy_mean_r: float
    expectancy_std_r: float
    profit_factor_mean: float
    max_drawdown_worst_pct: float
    drawdown_range_pct: float
    total_test_trades: int
    robustness_score: float
    sensitivity_status: str
    promotion_blockers: List[str]
    recommendation: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class Step206CandidateParameterSensitivityResult:
    status: str
    root: str
    source_step205_result_path: str
    evaluated_candidate_count: int
    sensitivity_variant_count: int
    robust_candidate_count: int
    watchlist_candidate_count: int
    blocked_candidate_count: int
    variant_json_path: str
    summary_csv_path: str
    summary_json_path: str
    markdown_report_path: str
    latest_result_path: str
    rr_offsets: List[float]
    split_ratios: List[float]
    parameter_sensitivity_execution_performed: bool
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
class Step206ValidationResult:
    status: str
    result_path: str
    result_hash_valid: bool
    source_step205_present: bool
    variant_json_exists: bool
    summary_csv_exists: bool
    summary_json_exists: bool
    markdown_report_exists: bool
    evaluated_candidates_present: bool
    has_parameter_variants: bool
    has_sensitivity_statuses: bool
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


def _result_hash_payload(result: Step206CandidateParameterSensitivityResult) -> Dict[str, Any]:
    payload = result.to_dict()
    payload.pop("result_sha256", None)
    return payload


def _std(values: List[float]) -> float:
    if len(values) <= 1:
        return 0.0
    mean = sum(values) / len(values)
    return (sum((x - mean) ** 2 for x in values) / len(values)) ** 0.5


def _load_candidates(root: Path, limit: int) -> List[Dict[str, Any]]:
    step205_path = root / "storage/latest/step205_walk_forward_validation_latest.json"
    if not step205_path.exists():
        execute_walk_forward_validation(root, write_output=True)
    step205 = _load_json(step205_path)
    wf_json = Path(step205.get("output_json_path", ""))
    rows: List[Dict[str, Any]] = []
    if wf_json.exists():
        payload = _load_json(wf_json)
        rows = payload.get("walk_forward_results", []) or payload.get("results", [])
    if not rows:
        rows = step205.get("top_review_candidates", [])
    eligible = [r for r in rows if r.get("walk_forward_status") != "WALK_FORWARD_BLOCKED"]
    if len(eligible) < min(limit, len(rows)):
        eligible.extend([r for r in rows if r.get("walk_forward_status") == "WALK_FORWARD_BLOCKED"])
    return eligible[:limit]


def _rr_variants(base_rr: float) -> List[float]:
    values = sorted({round(max(1.0, min(5.0, base_rr + offset)), 2) for offset in RR_OFFSETS})
    return values


def _run_test_segment_metrics(root: Path, *, timeframe: str, rr: float, side: str, permission_mode: str, split_ratio: float) -> Dict[str, Any]:
    df = _load_price_frame(root, timeframe)
    if len(df) < 80:
        raise ValueError(f"insufficient price rows for {timeframe}: {len(df)}")
    split_idx = max(40, min(len(df) - 20, int(len(df) * split_ratio)))
    warmup = min(30, split_idx)
    seg = df.iloc[split_idx - warmup :].reset_index(drop=True)
    max_hold = MAX_HOLD_BARS.get(timeframe, 48)
    trades: List[Dict[str, Any]] = []
    start_i = min(30, len(seg) - 3)
    for i in range(start_i, len(seg) - 2):
        row = seg.iloc[i]
        if not _price_structure_signal(row, side):
            continue
        if permission_mode == "research_signal_v2_permission_gate" and not _permission_gate_allows(row, side):
            continue
        trade = _simulate_trade(seg, i, side, rr, max_hold)
        if trade:
            trades.append(trade)
    exp = SimpleNamespace(
        experiment_id=f"sensitivity_{timeframe}_{rr}_{side}_{permission_mode}_{split_ratio}",
        comparison_group=f"{timeframe}_RR{rr}_{side}",
        timeframe=timeframe,
        rr=rr,
        side=side,
        permission_mode=permission_mode,
    )
    metrics = _compute_metrics(trades, seg, exp).to_dict()
    metrics["split_ratio"] = split_ratio
    metrics["price_rows"] = len(seg)
    return metrics


def _variant_blockers(metrics: Dict[str, Any], timeframe: str) -> List[str]:
    blockers: List[str] = []
    min_trades = max(MIN_VARIANT_TRADES, int(MIN_TRADE_COUNT_BY_TIMEFRAME.get(timeframe, 8) * 0.25))
    if int(metrics.get("total_trades", 0)) < min_trades:
        blockers.append("VARIANT_TRADE_COUNT_TOO_LOW")
    if float(metrics.get("expectancy_r", 0.0)) < MIN_VARIANT_EXPECTANCY_R:
        blockers.append("VARIANT_EXPECTANCY_BELOW_ZERO")
    if float(metrics.get("profit_factor", 0.0)) < MIN_VARIANT_PROFIT_FACTOR:
        blockers.append("VARIANT_PROFIT_FACTOR_BELOW_ONE")
    if abs(float(metrics.get("max_drawdown_pct", 0.0))) > MAX_VARIANT_DRAWDOWN_ABS_PCT:
        blockers.append("VARIANT_DRAWDOWN_ABOVE_LIMIT")
    return blockers


def _status_and_recommendation(pass_rate: float, exp_std: float, dd_range: float, blockers: List[str], score: float) -> Tuple[str, str]:
    if not blockers and pass_rate >= MIN_PASS_RATE_FOR_REVIEW and exp_std <= MAX_EXPECTANCY_STD_R and dd_range <= MAX_DRAWDOWN_RANGE_PCT and score > 20:
        return "PARAMETER_ROBUST_REVIEW_ONLY", "Candidate is comparatively stable across RR/split variants; proceed to expanded OOS and paper trading, not auto-promotion."
    if pass_rate >= 0.25 and len(blockers) <= 2:
        return "PARAMETER_SENSITIVITY_WATCHLIST", "Candidate has some stability but still needs more data, stricter controls, or parameter simplification."
    return "PARAMETER_SENSITIVITY_BLOCKED", "Do not promote; performance appears parameter-sensitive or insufficiently sampled."


def _blocker_summary(rows: Iterable[CandidateSensitivitySummary]) -> Dict[str, int]:
    summary: Dict[str, int] = {}
    for row in rows:
        if not row.promotion_blockers:
            summary["NO_BLOCKER"] = summary.get("NO_BLOCKER", 0) + 1
        for blocker in row.promotion_blockers:
            summary[blocker] = summary.get(blocker, 0) + 1
    return dict(sorted(summary.items()))


def _write_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = list(rows[0].keys()) if rows else ["candidate_rank", "comparison_group", "sensitivity_status"]
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            out = dict(row)
            out["promotion_blockers"] = "|".join(out.get("promotion_blockers", []))
            writer.writerow(out)


def _render_markdown(result: Step206CandidateParameterSensitivityResult, summaries: List[CandidateSensitivitySummary]) -> str:
    lines: List[str] = []
    lines.append("# Step206 v5 Candidate Parameter Sensitivity Test")
    lines.append("")
    lines.append("## Status")
    lines.append(f"- Status: `{result.status}`")
    lines.append(f"- Evaluated candidates: {result.evaluated_candidate_count}")
    lines.append(f"- Sensitivity variants: {result.sensitivity_variant_count}")
    lines.append(f"- Robust review candidates: {result.robust_candidate_count}")
    lines.append(f"- Watchlist candidates: {result.watchlist_candidate_count}")
    lines.append(f"- Blocked candidates: {result.blocked_candidate_count}")
    lines.append(f"- Auto strategy promotion: {result.auto_strategy_promotion}")
    lines.append(f"- Live order executed: {result.live_order_executed}")
    lines.append("")
    lines.append("## Parameter sweep")
    lines.append(f"- RR offsets: {', '.join(str(x) for x in result.rr_offsets)}")
    lines.append(f"- Split ratios: {', '.join(str(x) for x in result.split_ratios)}")
    lines.append("")
    lines.append("## Top sensitivity summaries")
    for row in summaries[:10]:
        blockers = ", ".join(row.promotion_blockers) if row.promotion_blockers else "none"
        lines.append(
            f"- #{row.candidate_rank} `{row.comparison_group}` {row.sensitivity_status}: "
            f"pass_rate={row.pass_rate:.2f}, exp_mean={row.expectancy_mean_r:.4f}, "
            f"exp_std={row.expectancy_std_r:.4f}, worst_dd={row.max_drawdown_worst_pct:.2f}, "
            f"score={row.robustness_score:.2f}, blockers={blockers}"
        )
    lines.append("")
    lines.append("## Blocker summary")
    for blocker, count in result.blocker_summary.items():
        lines.append(f"- {blocker}: {count}")
    lines.append("")
    lines.append("## Policy")
    lines.append("- Parameter robust candidates are review-only and must not be auto-promoted.")
    lines.append("- This step detects overfitting to a single RR or split ratio.")
    lines.append("- No external API call, venue adapter call, Telegram real send, or live order execution is performed.")
    lines.append("")
    return "\n".join(lines) + "\n"


def execute_candidate_parameter_sensitivity(root: str | Path, *, write_output: bool = True, candidate_limit: int = CANDIDATE_LIMIT) -> Step206CandidateParameterSensitivityResult:
    root_path = Path(root).resolve()
    step205_path = root_path / "storage/latest/step205_walk_forward_validation_latest.json"
    candidates = _load_candidates(root_path, candidate_limit)
    variants: List[SensitivityVariantResult] = []
    summaries: List[CandidateSensitivitySummary] = []

    for idx, candidate in enumerate(candidates, start=1):
        timeframe = str(candidate.get("timeframe"))
        side = str(candidate.get("side"))
        permission_mode = str(candidate.get("preferred_mode") or candidate.get("permission_mode") or "price_structure_only")
        base_rr = float(candidate.get("rr", 2.0))
        group = str(candidate.get("comparison_group", f"{timeframe}_RR{base_rr}_{side}"))
        candidate_variants: List[SensitivityVariantResult] = []
        for rr in _rr_variants(base_rr):
            for split_ratio in SPLIT_RATIOS:
                metrics = _run_test_segment_metrics(root_path, timeframe=timeframe, rr=rr, side=side, permission_mode=permission_mode, split_ratio=split_ratio)
                blockers = _variant_blockers(metrics, timeframe)
                row = SensitivityVariantResult(
                    candidate_rank=int(candidate.get("rank", idx)),
                    comparison_group=group,
                    timeframe=timeframe,
                    base_rr=base_rr,
                    tested_rr=rr,
                    split_ratio=split_ratio,
                    side=side,
                    permission_mode=permission_mode,
                    test_total_trades=int(metrics.get("total_trades", 0)),
                    test_expectancy_r=float(metrics.get("expectancy_r", 0.0)),
                    test_profit_factor=float(metrics.get("profit_factor", 0.0)),
                    test_max_drawdown_pct=float(metrics.get("max_drawdown_pct", 0.0)),
                    test_win_rate=float(metrics.get("win_rate", 0.0)),
                    test_average_r=float(metrics.get("average_r", 0.0)),
                    test_mfe_r=float(metrics.get("mfe_r", 0.0)),
                    test_mae_r=float(metrics.get("mae_r", 0.0)),
                    pass_variant=not blockers,
                    variant_blockers=blockers,
                )
                variants.append(row)
                candidate_variants.append(row)
        exp_values = [v.test_expectancy_r for v in candidate_variants]
        pf_values = [v.test_profit_factor for v in candidate_variants]
        dd_abs_values = [abs(v.test_max_drawdown_pct) for v in candidate_variants]
        passed = sum(1 for v in candidate_variants if v.pass_variant)
        variant_count = len(candidate_variants)
        pass_rate = passed / variant_count if variant_count else 0.0
        exp_mean = sum(exp_values) / len(exp_values) if exp_values else 0.0
        pf_mean = sum(pf_values) / len(pf_values) if pf_values else 0.0
        exp_std = _std(exp_values)
        worst_dd = max(dd_abs_values) if dd_abs_values else 0.0
        dd_range = (max(dd_abs_values) - min(dd_abs_values)) if dd_abs_values else 0.0
        blockers: List[str] = []
        if pass_rate < MIN_PASS_RATE_FOR_REVIEW:
            blockers.append("PARAMETER_PASS_RATE_TOO_LOW")
        if exp_std > MAX_EXPECTANCY_STD_R:
            blockers.append("EXPECTANCY_UNSTABLE_ACROSS_PARAMETERS")
        if dd_range > MAX_DRAWDOWN_RANGE_PCT:
            blockers.append("DRAWDOWN_UNSTABLE_ACROSS_PARAMETERS")
        if sum(v.test_total_trades for v in candidate_variants) < MIN_VARIANT_TRADES * max(1, variant_count // 2):
            blockers.append("AGGREGATE_VARIANT_TRADE_COUNT_TOO_LOW")
        score = round((pass_rate * 45.0) + (exp_mean * 80.0) + min(pf_mean, 4.0) * 8.0 - (exp_std * 25.0) - (worst_dd * 0.8) - (len(blockers) * 10.0), 6)
        status, recommendation = _status_and_recommendation(pass_rate, exp_std, dd_range, blockers, score)
        summaries.append(
            CandidateSensitivitySummary(
                candidate_rank=int(candidate.get("rank", idx)),
                comparison_group=group,
                timeframe=timeframe,
                side=side,
                permission_mode=permission_mode,
                base_rr=base_rr,
                tested_variant_count=variant_count,
                passed_variant_count=passed,
                pass_rate=float(pass_rate),
                expectancy_mean_r=float(exp_mean),
                expectancy_std_r=float(exp_std),
                profit_factor_mean=float(pf_mean),
                max_drawdown_worst_pct=float(worst_dd),
                drawdown_range_pct=float(dd_range),
                total_test_trades=sum(v.test_total_trades for v in candidate_variants),
                robustness_score=float(score),
                sensitivity_status=status,
                promotion_blockers=blockers,
                recommendation=recommendation,
            )
        )

    summaries.sort(key=lambda x: (x.sensitivity_status == "PARAMETER_ROBUST_REVIEW_ONLY", x.robustness_score), reverse=True)
    variant_json_path = root_path / "data/reports/step206_candidate_parameter_sensitivity_variants.json"
    summary_csv_path = root_path / "data/reports/step206_candidate_parameter_sensitivity_summary.csv"
    summary_json_path = root_path / "data/reports/step206_candidate_parameter_sensitivity_summary.json"
    markdown_report_path = root_path / "data/reports/step206_candidate_parameter_sensitivity_report.md"
    latest_path = root_path / "storage/latest/step206_candidate_parameter_sensitivity_latest.json"
    blocker_summary = _blocker_summary(summaries)
    result = Step206CandidateParameterSensitivityResult(
        status=STEP206_STATUS_OK,
        root=str(root_path),
        source_step205_result_path=str(step205_path),
        evaluated_candidate_count=len(candidates),
        sensitivity_variant_count=len(variants),
        robust_candidate_count=sum(1 for s in summaries if s.sensitivity_status == "PARAMETER_ROBUST_REVIEW_ONLY"),
        watchlist_candidate_count=sum(1 for s in summaries if s.sensitivity_status == "PARAMETER_SENSITIVITY_WATCHLIST"),
        blocked_candidate_count=sum(1 for s in summaries if s.sensitivity_status == "PARAMETER_SENSITIVITY_BLOCKED"),
        variant_json_path=str(variant_json_path),
        summary_csv_path=str(summary_csv_path),
        summary_json_path=str(summary_json_path),
        markdown_report_path=str(markdown_report_path),
        latest_result_path=str(latest_path),
        rr_offsets=list(RR_OFFSETS),
        split_ratios=list(SPLIT_RATIOS),
        parameter_sensitivity_execution_performed=True,
        auto_strategy_promotion=False,
        external_api_call_performed=False,
        live_order_executed=False,
        real_adapter_call_performed=False,
        telegram_real_send=False,
        production_cutover_executable=False,
        live_mode_enable_allowed=False,
        top_summaries=[s.to_dict() for s in summaries[:10]],
        blocker_summary=blocker_summary,
    )
    result.result_sha256 = _sha256_text(_canonical_json(_result_hash_payload(result)))
    if write_output:
        _write_json(variant_json_path, {"variants": [v.to_dict() for v in variants]})
        _write_json(summary_json_path, {"summaries": [s.to_dict() for s in summaries]})
        _write_csv(summary_csv_path, [s.to_dict() for s in summaries])
        markdown_report_path.write_text(_render_markdown(result, summaries), encoding="utf-8")
        _write_json(latest_path, result.to_dict())
    return result


def validate_candidate_parameter_sensitivity(root: str | Path) -> Step206ValidationResult:
    root_path = Path(root).resolve()
    result_path = root_path / "storage/latest/step206_candidate_parameter_sensitivity_latest.json"
    failures: List[str] = []
    if not result_path.exists():
        failures.append("missing step206 latest result")
        return Step206ValidationResult(
            status="STEP206_V5_CANDIDATE_PARAMETER_SENSITIVITY_VALIDATION_FAILED",
            result_path=str(result_path),
            result_hash_valid=False,
            source_step205_present=False,
            variant_json_exists=False,
            summary_csv_exists=False,
            summary_json_exists=False,
            markdown_report_exists=False,
            evaluated_candidates_present=False,
            has_parameter_variants=False,
            has_sensitivity_statuses=False,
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
    summary_json_path = Path(payload.get("summary_json_path", ""))
    has_statuses = False
    if summary_json_path.exists():
        summaries = _load_json(summary_json_path).get("summaries", [])
        statuses = {x.get("sensitivity_status") for x in summaries}
        has_statuses = bool(statuses & {"PARAMETER_ROBUST_REVIEW_ONLY", "PARAMETER_SENSITIVITY_WATCHLIST", "PARAMETER_SENSITIVITY_BLOCKED"})
    checks = {
        "result_hash_valid": result_hash_valid,
        "source_step205_present": Path(payload.get("source_step205_result_path", "")).exists(),
        "variant_json_exists": Path(payload.get("variant_json_path", "")).exists(),
        "summary_csv_exists": Path(payload.get("summary_csv_path", "")).exists(),
        "summary_json_exists": summary_json_path.exists(),
        "markdown_report_exists": Path(payload.get("markdown_report_path", "")).exists(),
        "evaluated_candidates_present": int(payload.get("evaluated_candidate_count", 0)) > 0,
        "has_parameter_variants": int(payload.get("sensitivity_variant_count", 0)) >= int(payload.get("evaluated_candidate_count", 0)) * 3,
        "has_sensitivity_statuses": has_statuses,
        "no_auto_promotion": payload.get("auto_strategy_promotion") is False,
        "no_external_api_calls": payload.get("external_api_call_performed") is False,
        "no_live_side_effects": payload.get("live_order_executed") is False and payload.get("real_adapter_call_performed") is False and payload.get("telegram_real_send") is False,
    }
    for name, ok in checks.items():
        if not ok:
            failures.append(name)
    return Step206ValidationResult(
        status=STEP206_VALIDATION_OK if not failures else "STEP206_V5_CANDIDATE_PARAMETER_SENSITIVITY_VALIDATION_FAILED",
        result_path=str(result_path),
        result_hash_valid=checks["result_hash_valid"],
        source_step205_present=checks["source_step205_present"],
        variant_json_exists=checks["variant_json_exists"],
        summary_csv_exists=checks["summary_csv_exists"],
        summary_json_exists=checks["summary_json_exists"],
        markdown_report_exists=checks["markdown_report_exists"],
        evaluated_candidates_present=checks["evaluated_candidates_present"],
        has_parameter_variants=checks["has_parameter_variants"],
        has_sensitivity_statuses=checks["has_sensitivity_statuses"],
        no_auto_promotion=checks["no_auto_promotion"],
        no_external_api_calls=checks["no_external_api_calls"],
        no_live_side_effects=checks["no_live_side_effects"],
        blocking_failure_count=len(failures),
        blocking_failures=failures,
    )
