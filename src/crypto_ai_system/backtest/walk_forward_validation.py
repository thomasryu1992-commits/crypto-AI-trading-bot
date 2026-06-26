from __future__ import annotations

import csv
import hashlib
import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, Iterable, List, Tuple

from crypto_ai_system.backtest.backtest_result_ranking import execute_backtest_result_ranking
from crypto_ai_system.backtest.strategy_matrix_execution import (
    MAX_HOLD_BARS,
    MIN_TRADE_COUNT_BY_TIMEFRAME,
    _compute_metrics,
    _load_price_frame,
    _permission_gate_allows,
    _price_structure_signal,
    _simulate_trade,
)

STEP205_STATUS_OK = "STEP205_V5_WALK_FORWARD_VALIDATION_OK"
STEP205_VALIDATION_OK = "STEP205_V5_WALK_FORWARD_VALIDATION_VALIDATION_OK"

TRAIN_RATIO = 0.70
TOP_CANDIDATE_LIMIT = 10
MIN_TEST_TRADE_RATIO = 0.25
MAX_EXPECTANCY_DECAY_R = 0.35
MAX_DRAWDOWN_WORSENING_PCT = 8.0
MIN_TEST_EXPECTANCY_R = 0.02
MIN_TEST_PROFIT_FACTOR = 1.05
MAX_TEST_DRAWDOWN_ABS_PCT = 18.0


@dataclass
class WalkForwardCandidateResult:
    rank: int
    comparison_group: str
    timeframe: str
    rr: float
    side: str
    preferred_mode: str
    source_promotion_status: str
    train_total_trades: int
    test_total_trades: int
    train_expectancy_r: float
    test_expectancy_r: float
    expectancy_decay_r: float
    train_profit_factor: float
    test_profit_factor: float
    train_max_drawdown_pct: float
    test_max_drawdown_pct: float
    drawdown_worsening_pct: float
    test_win_rate: float
    test_average_r: float
    test_mfe_r: float
    test_mae_r: float
    test_trade_frequency_per_day: float
    stability_score: float
    walk_forward_status: str
    promotion_blockers: List[str]
    recommendation: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class Step205WalkForwardValidationResult:
    status: str
    root: str
    source_step204_result_path: str
    evaluated_candidate_count: int
    review_candidate_count: int
    watchlist_candidate_count: int
    blocked_candidate_count: int
    top_review_candidates: List[Dict[str, Any]]
    blocker_summary: Dict[str, int]
    train_ratio: float
    output_json_path: str
    output_csv_path: str
    markdown_report_path: str
    latest_result_path: str
    walk_forward_execution_performed: bool
    auto_strategy_promotion: bool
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
class Step205ValidationResult:
    status: str
    result_path: str
    result_hash_valid: bool
    source_step204_present: bool
    output_json_exists: bool
    output_csv_exists: bool
    markdown_report_exists: bool
    evaluated_candidates_present: bool
    has_in_sample_out_of_sample_metrics: bool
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


def _result_hash_payload(result: Step205WalkForwardValidationResult) -> Dict[str, Any]:
    payload = result.to_dict()
    payload.pop("result_sha256", None)
    return payload


def _choose_candidates(step204_payload: Dict[str, Any], limit: int = TOP_CANDIDATE_LIMIT) -> List[Dict[str, Any]]:
    ranking_json = Path(step204_payload.get("ranking_json_path", ""))
    ranked: List[Dict[str, Any]] = []
    if ranking_json.exists():
        ranked = _load_json(ranking_json).get("ranked_candidates", [])
    if not ranked:
        ranked = step204_payload.get("top_candidates", [])
    # Promotion candidates first, then watchlist by rank. Blocked candidates are excluded from walk-forward unless needed for count.
    eligible = [x for x in ranked if x.get("promotion_status") != "PROMOTION_BLOCKED"]
    if len(eligible) < min(limit, len(ranked)):
        eligible.extend([x for x in ranked if x.get("promotion_status") == "PROMOTION_BLOCKED"])
    return eligible[:limit]


def _run_segment_metrics(root: Path, *, timeframe: str, rr: float, side: str, permission_mode: str, segment: str) -> Dict[str, Any]:
    df = _load_price_frame(root, timeframe)
    if len(df) < 80:
        raise ValueError(f"insufficient price rows for {timeframe}: {len(df)}")
    split_idx = max(40, min(len(df) - 20, int(len(df) * TRAIN_RATIO)))
    if segment == "train":
        seg = df.iloc[:split_idx].reset_index(drop=True)
    elif segment == "test":
        # keep a small warm-up overlap so indicators and previous candle state remain usable, but entries start after warm-up.
        warmup = min(30, split_idx)
        seg = df.iloc[split_idx - warmup :].reset_index(drop=True)
    else:
        raise ValueError(f"unknown segment: {segment}")

    max_hold = MAX_HOLD_BARS.get(timeframe, 48)
    trades: List[Dict[str, Any]] = []
    start_i = 30 if segment == "train" else min(30, len(seg) - 3)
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
        experiment_id=f"walk_forward_{timeframe}_{rr}_{side}_{permission_mode}_{segment}",
        comparison_group=f"{timeframe}_RR{rr}_{side}",
        timeframe=timeframe,
        rr=rr,
        side=side,
        permission_mode=permission_mode,
    )
    metrics = _compute_metrics(trades, seg, exp).to_dict()
    metrics["segment"] = segment
    metrics["price_rows"] = len(seg)
    return metrics


def _blockers(candidate: Dict[str, Any], train: Dict[str, Any], test: Dict[str, Any]) -> List[str]:
    blockers: List[str] = []
    timeframe = str(candidate.get("timeframe", test.get("timeframe", "")))
    preferred_min = MIN_TRADE_COUNT_BY_TIMEFRAME.get(timeframe, 8)
    min_test_trades = max(3, int(preferred_min * MIN_TEST_TRADE_RATIO))
    test_trades = int(test.get("total_trades", 0))
    train_trades = int(train.get("total_trades", 0))
    test_exp = float(test.get("expectancy_r", 0.0))
    train_exp = float(train.get("expectancy_r", 0.0))
    exp_decay = train_exp - test_exp
    test_pf = float(test.get("profit_factor", 0.0))
    test_dd_abs = abs(float(test.get("max_drawdown_pct", 0.0)))
    train_dd_abs = abs(float(train.get("max_drawdown_pct", 0.0)))
    dd_worsening = test_dd_abs - train_dd_abs

    if test_trades < min_test_trades:
        blockers.append("OUT_OF_SAMPLE_TRADE_COUNT_TOO_LOW")
    if train_trades < preferred_min:
        blockers.append("IN_SAMPLE_TRADE_COUNT_TOO_LOW")
    if test_exp < MIN_TEST_EXPECTANCY_R:
        blockers.append("OUT_OF_SAMPLE_EXPECTANCY_BELOW_THRESHOLD")
    if test_pf < MIN_TEST_PROFIT_FACTOR:
        blockers.append("OUT_OF_SAMPLE_PROFIT_FACTOR_BELOW_THRESHOLD")
    if test_dd_abs > MAX_TEST_DRAWDOWN_ABS_PCT:
        blockers.append("OUT_OF_SAMPLE_DRAWDOWN_ABOVE_THRESHOLD")
    if exp_decay > MAX_EXPECTANCY_DECAY_R:
        blockers.append("EXPECTANCY_DECAY_TOO_HIGH")
    if dd_worsening > MAX_DRAWDOWN_WORSENING_PCT:
        blockers.append("DRAWDOWN_WORSENED_OUT_OF_SAMPLE")
    if candidate.get("preferred_mode") == "research_signal_v2_permission_gate" and test_trades == 0:
        blockers.append("PERMISSION_GATE_REMOVED_ALL_OUT_OF_SAMPLE_TRADES")
    return blockers


def _stability_score(train: Dict[str, Any], test: Dict[str, Any], blockers: List[str]) -> float:
    train_exp = float(train.get("expectancy_r", 0.0))
    test_exp = float(test.get("expectancy_r", 0.0))
    test_pf = min(float(test.get("profit_factor", 0.0)), 5.0)
    test_dd_abs = abs(float(test.get("max_drawdown_pct", 0.0)))
    test_trades = int(test.get("total_trades", 0))
    exp_component = test_exp * 120.0
    stability_component = max(0.0, 1.0 - abs(train_exp - test_exp) / 0.75) * 20.0
    pf_component = test_pf * 8.0
    sample_component = min(test_trades / 20.0, 1.0) * 12.0
    drawdown_component = max(0.0, 1.0 - test_dd_abs / 30.0) * 10.0
    penalty = len(blockers) * 15.0
    return round(exp_component + stability_component + pf_component + sample_component + drawdown_component - penalty, 6)


def _status_and_recommendation(candidate: Dict[str, Any], blockers: List[str], score: float) -> Tuple[str, str]:
    source_status = str(candidate.get("promotion_status", ""))
    if not blockers and source_status == "PROMOTION_CANDIDATE_REVIEW_ONLY" and score >= 25.0:
        return "WALK_FORWARD_REVIEW_CANDIDATE", "Proceed to out-of-sample expansion and paper trading review; do not auto-promote."
    if len(blockers) <= 2 and score >= 5.0:
        return "WALK_FORWARD_WATCHLIST", "Keep on watchlist and revalidate with more data or stricter parameter controls."
    return "WALK_FORWARD_BLOCKED", "Do not promote; blocker remediation and additional validation required."


def _blocker_summary(rows: Iterable[WalkForwardCandidateResult]) -> Dict[str, int]:
    summary: Dict[str, int] = {}
    for row in rows:
        if not row.promotion_blockers:
            summary["NO_BLOCKER"] = summary.get("NO_BLOCKER", 0) + 1
        for blocker in row.promotion_blockers:
            summary[blocker] = summary.get(blocker, 0) + 1
    return dict(sorted(summary.items()))


def _write_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = list(rows[0].keys()) if rows else ["rank", "comparison_group", "walk_forward_status"]
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            out = dict(row)
            out["promotion_blockers"] = "|".join(out.get("promotion_blockers", []))
            writer.writerow(out)


def _render_markdown(result: Step205WalkForwardValidationResult, rows: List[WalkForwardCandidateResult]) -> str:
    lines: List[str] = []
    lines.append("# Step205 v5 Walk-Forward Validation for Top Candidates")
    lines.append("")
    lines.append("## Status")
    lines.append(f"- Status: `{result.status}`")
    lines.append(f"- Evaluated candidates: {result.evaluated_candidate_count}")
    lines.append(f"- Review candidates: {result.review_candidate_count}")
    lines.append(f"- Watchlist candidates: {result.watchlist_candidate_count}")
    lines.append(f"- Blocked candidates: {result.blocked_candidate_count}")
    lines.append(f"- Auto strategy promotion: {result.auto_strategy_promotion}")
    lines.append(f"- Live order executed: {result.live_order_executed}")
    lines.append("")
    lines.append("## Top walk-forward results")
    for row in rows[:10]:
        blockers = ", ".join(row.promotion_blockers) if row.promotion_blockers else "none"
        lines.append(
            f"- #{row.rank} `{row.comparison_group}` {row.side} {row.timeframe} RR {row.rr}: "
            f"{row.walk_forward_status}, test_exp={row.test_expectancy_r:.4f}, "
            f"test_trades={row.test_total_trades}, score={row.stability_score:.2f}, blockers={blockers}"
        )
    lines.append("")
    lines.append("## Blocker summary")
    for blocker, count in result.blocker_summary.items():
        lines.append(f"- {blocker}: {count}")
    lines.append("")
    lines.append("## Policy")
    lines.append("- Walk-forward review candidates are not promoted automatically.")
    lines.append("- A candidate must still pass expanded out-of-sample tests, paper trading, and operator review.")
    lines.append("- No external API call, venue adapter call, Telegram real send, or live order execution is performed.")
    lines.append("")
    return "\n".join(lines) + "\n"


def execute_walk_forward_validation(root: str | Path, *, write_output: bool = True, candidate_limit: int = TOP_CANDIDATE_LIMIT) -> Step205WalkForwardValidationResult:
    root_path = Path(root).resolve()
    step204_result_path = root_path / "storage/latest/step204_backtest_result_ranking_latest.json"
    if not step204_result_path.exists():
        execute_backtest_result_ranking(root_path, write_output=True)
    step204 = _load_json(step204_result_path)
    candidates = _choose_candidates(step204, limit=candidate_limit)
    wf_rows: List[WalkForwardCandidateResult] = []
    for candidate in candidates:
        train = _run_segment_metrics(
            root_path,
            timeframe=str(candidate.get("timeframe")),
            rr=float(candidate.get("rr")),
            side=str(candidate.get("side")),
            permission_mode=str(candidate.get("preferred_mode", "price_structure_only")),
            segment="train",
        )
        test = _run_segment_metrics(
            root_path,
            timeframe=str(candidate.get("timeframe")),
            rr=float(candidate.get("rr")),
            side=str(candidate.get("side")),
            permission_mode=str(candidate.get("preferred_mode", "price_structure_only")),
            segment="test",
        )
        blockers = _blockers(candidate, train, test)
        score = _stability_score(train, test, blockers)
        status, recommendation = _status_and_recommendation(candidate, blockers, score)
        train_dd_abs = abs(float(train.get("max_drawdown_pct", 0.0)))
        test_dd_abs = abs(float(test.get("max_drawdown_pct", 0.0)))
        wf_rows.append(
            WalkForwardCandidateResult(
                rank=int(candidate.get("rank", len(wf_rows) + 1)),
                comparison_group=str(candidate.get("comparison_group")),
                timeframe=str(candidate.get("timeframe")),
                rr=float(candidate.get("rr")),
                side=str(candidate.get("side")),
                preferred_mode=str(candidate.get("preferred_mode")),
                source_promotion_status=str(candidate.get("promotion_status")),
                train_total_trades=int(train.get("total_trades", 0)),
                test_total_trades=int(test.get("total_trades", 0)),
                train_expectancy_r=float(train.get("expectancy_r", 0.0)),
                test_expectancy_r=float(test.get("expectancy_r", 0.0)),
                expectancy_decay_r=float(train.get("expectancy_r", 0.0)) - float(test.get("expectancy_r", 0.0)),
                train_profit_factor=float(train.get("profit_factor", 0.0)),
                test_profit_factor=float(test.get("profit_factor", 0.0)),
                train_max_drawdown_pct=float(train.get("max_drawdown_pct", 0.0)),
                test_max_drawdown_pct=float(test.get("max_drawdown_pct", 0.0)),
                drawdown_worsening_pct=test_dd_abs - train_dd_abs,
                test_win_rate=float(test.get("win_rate", 0.0)),
                test_average_r=float(test.get("average_r", 0.0)),
                test_mfe_r=float(test.get("mfe_r", 0.0)),
                test_mae_r=float(test.get("mae_r", 0.0)),
                test_trade_frequency_per_day=float(test.get("trade_frequency_per_day", 0.0)),
                stability_score=score,
                walk_forward_status=status,
                promotion_blockers=blockers,
                recommendation=recommendation,
            )
        )
    wf_rows.sort(key=lambda x: (x.walk_forward_status == "WALK_FORWARD_REVIEW_CANDIDATE", x.stability_score), reverse=True)
    for idx, row in enumerate(wf_rows, 1):
        row.rank = idx
    row_payload = [r.to_dict() for r in wf_rows]
    blocker_summary = _blocker_summary(wf_rows)
    review_count = sum(1 for r in wf_rows if r.walk_forward_status == "WALK_FORWARD_REVIEW_CANDIDATE")
    watch_count = sum(1 for r in wf_rows if r.walk_forward_status == "WALK_FORWARD_WATCHLIST")
    blocked_count = sum(1 for r in wf_rows if r.walk_forward_status == "WALK_FORWARD_BLOCKED")

    output_json_path = root_path / "data/reports/step205_walk_forward_validation_results.json"
    output_csv_path = root_path / "data/reports/step205_walk_forward_validation_results.csv"
    markdown_report_path = root_path / "data/reports/step205_walk_forward_validation_report.md"
    latest_result_path = root_path / "storage/latest/step205_walk_forward_validation_latest.json"
    result = Step205WalkForwardValidationResult(
        status=STEP205_STATUS_OK,
        root=str(root_path),
        source_step204_result_path=str(step204_result_path),
        evaluated_candidate_count=len(wf_rows),
        review_candidate_count=review_count,
        watchlist_candidate_count=watch_count,
        blocked_candidate_count=blocked_count,
        top_review_candidates=row_payload[:10],
        blocker_summary=blocker_summary,
        train_ratio=TRAIN_RATIO,
        output_json_path=str(output_json_path),
        output_csv_path=str(output_csv_path),
        markdown_report_path=str(markdown_report_path),
        latest_result_path=str(latest_result_path),
        walk_forward_execution_performed=True,
        auto_strategy_promotion=False,
        external_api_call_performed=False,
        live_order_executed=False,
        real_adapter_call_performed=False,
        telegram_real_send=False,
        production_cutover_executable=False,
        live_mode_enable_allowed=False,
    )
    result.result_sha256 = _sha256_text(_canonical_json(_result_hash_payload(result)))
    if write_output:
        _write_json(output_json_path, {"walk_forward_candidates": row_payload, "blocker_summary": blocker_summary})
        _write_csv(output_csv_path, row_payload)
        markdown_report_path.write_text(_render_markdown(result, wf_rows), encoding="utf-8")
        _write_json(latest_result_path, result.to_dict())
    return result


def validate_walk_forward_validation(root: str | Path) -> Step205ValidationResult:
    root_path = Path(root).resolve()
    result_path = root_path / "storage/latest/step205_walk_forward_validation_latest.json"
    failures: List[str] = []
    if not result_path.exists():
        failures.append("missing step205 latest result")
        return Step205ValidationResult(
            status="STEP205_V5_WALK_FORWARD_VALIDATION_VALIDATION_FAILED",
            result_path=str(result_path),
            result_hash_valid=False,
            source_step204_present=False,
            output_json_exists=False,
            output_csv_exists=False,
            markdown_report_exists=False,
            evaluated_candidates_present=False,
            has_in_sample_out_of_sample_metrics=False,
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
    rows = payload.get("top_review_candidates", [])
    checks = {
        "source_step204_present": Path(payload.get("source_step204_result_path", "")).exists(),
        "output_json_exists": Path(payload.get("output_json_path", "")).exists(),
        "output_csv_exists": Path(payload.get("output_csv_path", "")).exists(),
        "markdown_report_exists": Path(payload.get("markdown_report_path", "")).exists(),
        "evaluated_candidates_present": payload.get("evaluated_candidate_count", 0) > 0 and bool(rows),
        "has_in_sample_out_of_sample_metrics": bool(rows)
        and all("train_expectancy_r" in r and "test_expectancy_r" in r and "test_total_trades" in r for r in rows),
        "no_auto_promotion": payload.get("auto_strategy_promotion") is False,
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
    return Step205ValidationResult(
        status=STEP205_VALIDATION_OK if not failures else "STEP205_V5_WALK_FORWARD_VALIDATION_VALIDATION_FAILED",
        result_path=str(result_path),
        result_hash_valid=result_hash_valid,
        blocking_failure_count=len(failures),
        blocking_failures=failures,
        **checks,
    )
