from __future__ import annotations

import csv
import hashlib
import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from crypto_ai_system.backtest.expanded_oos_validation import execute_expanded_oos_validation

STEP208_STATUS_OK = "STEP208_V5_PAPER_TRADING_CANDIDATE_REGISTRY_OK"
STEP208_VALIDATION_OK = "STEP208_V5_PAPER_TRADING_CANDIDATE_REGISTRY_VALIDATION_OK"

MIN_EXPANDED_SCORE = 20.0
MAX_REGISTRY_CANDIDATES = 10
PAPER_OBSERVATION_DAYS = 28
MIN_PAPER_TRADES = 20


@dataclass
class PaperTradingCandidate:
    registry_id: str
    candidate_rank: int
    comparison_group: str
    timeframe: str
    rr: float
    side: str
    permission_mode: str
    expanded_oos_score: float
    oos_window_pass_rate: float
    regime_pass_rate: float
    expectancy_mean_r: float
    expectancy_worst_r: float
    profit_factor_mean: float
    max_drawdown_worst_pct: float
    total_oos_trades: int
    source_status: str
    registry_status: str
    paper_observation_days_required: int
    min_paper_trades_required: int
    paper_tracking_enabled: bool
    auto_strategy_promotion: bool
    live_trading_allowed: bool
    blockers: List[str]
    review_notes: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class Step208PaperTradingCandidateRegistryResult:
    status: str
    root: str
    source_step207_result_path: str
    candidate_count: int
    registry_review_count: int
    registry_watchlist_count: int
    registry_blocked_count: int
    registry_json_path: str
    registry_csv_path: str
    registry_markdown_path: str
    latest_result_path: str
    paper_candidate_registry_created: bool
    paper_tracking_enabled: bool
    paper_trade_execution_enabled: bool
    auto_strategy_promotion: bool
    external_api_call_performed: bool
    live_order_executed: bool
    real_adapter_call_performed: bool
    telegram_real_send: bool
    production_cutover_executable: bool
    live_mode_enable_allowed: bool
    candidates: List[Dict[str, Any]]
    blocker_summary: Dict[str, int]
    timestamp_utc: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    result_sha256: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class Step208ValidationResult:
    status: str
    result_path: str
    result_hash_valid: bool
    source_step207_present: bool
    registry_json_exists: bool
    registry_csv_exists: bool
    registry_markdown_exists: bool
    candidates_present: bool
    paper_tracking_enabled: bool
    no_paper_trade_execution: bool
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


def _write_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    headers = list(rows[0].keys())
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=headers)
        writer.writeheader()
        writer.writerows(rows)


def _ensure_step207(root: Path) -> Dict[str, Any]:
    path = root / "storage/latest/step207_expanded_oos_validation_latest.json"
    if not path.exists():
        execute_expanded_oos_validation(root, write_output=True)
    return _load_json(path)


def _load_step207_summaries(root: Path) -> List[Dict[str, Any]]:
    step207 = _ensure_step207(root)
    summary_path = Path(step207.get("summary_json_path", ""))
    if not summary_path.exists():
        execute_expanded_oos_validation(root, write_output=True)
    payload = _load_json(summary_path)
    summaries = payload.get("expanded_oos_summaries", [])
    return [s for s in summaries if s.get("expanded_oos_status") in {"EXPANDED_OOS_REVIEW_ONLY", "EXPANDED_OOS_WATCHLIST"}]


def _candidate_status(summary: Dict[str, Any]) -> tuple[str, List[str], str]:
    blockers = list(summary.get("blockers", []) or [])
    score = float(summary.get("expanded_oos_score", 0.0))
    status = str(summary.get("expanded_oos_status", ""))
    if status == "EXPANDED_OOS_REVIEW_ONLY" and score >= MIN_EXPANDED_SCORE and not blockers:
        return "PAPER_CANDIDATE_REVIEW_ONLY", [], "Register for paper observation only; no auto-promotion or live trading."
    if status in {"EXPANDED_OOS_REVIEW_ONLY", "EXPANDED_OOS_WATCHLIST"}:
        return "PAPER_CANDIDATE_WATCHLIST", blockers or ["PAPER_OBSERVATION_REQUIRED"], "Register as watchlist paper candidate; require longer evidence before promotion review."
    return "PAPER_CANDIDATE_BLOCKED", blockers or ["SOURCE_CANDIDATE_NOT_REVIEWABLE"], "Do not register for active paper tracking."


def _build_candidates(summaries: List[Dict[str, Any]]) -> List[PaperTradingCandidate]:
    candidates: List[PaperTradingCandidate] = []
    for idx, s in enumerate(summaries[:MAX_REGISTRY_CANDIDATES], start=1):
        status, blockers, notes = _candidate_status(s)
        group = str(s.get("comparison_group", f"candidate_{idx}"))
        registry_id = f"paper_{idx:02d}_{hashlib.sha1(group.encode('utf-8')).hexdigest()[:8]}"
        candidates.append(PaperTradingCandidate(
            registry_id=registry_id,
            candidate_rank=int(s.get("candidate_rank", idx)),
            comparison_group=group,
            timeframe=str(s.get("timeframe", "")),
            rr=float(s.get("rr", 0.0)),
            side=str(s.get("side", "")),
            permission_mode=str(s.get("permission_mode", "")),
            expanded_oos_score=float(s.get("expanded_oos_score", 0.0)),
            oos_window_pass_rate=float(s.get("oos_window_pass_rate", 0.0)),
            regime_pass_rate=float(s.get("regime_pass_rate", 0.0)),
            expectancy_mean_r=float(s.get("expectancy_mean_r", 0.0)),
            expectancy_worst_r=float(s.get("expectancy_worst_r", 0.0)),
            profit_factor_mean=float(s.get("profit_factor_mean", 0.0)),
            max_drawdown_worst_pct=float(s.get("max_drawdown_worst_pct", 0.0)),
            total_oos_trades=int(s.get("total_oos_trades", 0)),
            source_status=str(s.get("expanded_oos_status", "")),
            registry_status=status,
            paper_observation_days_required=PAPER_OBSERVATION_DAYS,
            min_paper_trades_required=MIN_PAPER_TRADES,
            paper_tracking_enabled=status in {"PAPER_CANDIDATE_REVIEW_ONLY", "PAPER_CANDIDATE_WATCHLIST"},
            auto_strategy_promotion=False,
            live_trading_allowed=False,
            blockers=blockers,
            review_notes=notes,
        ))
    return candidates


def _blocker_summary(candidates: List[PaperTradingCandidate]) -> Dict[str, int]:
    out: Dict[str, int] = {}
    for c in candidates:
        if not c.blockers:
            out["NO_BLOCKER"] = out.get("NO_BLOCKER", 0) + 1
        for b in c.blockers:
            out[b] = out.get(b, 0) + 1
    return dict(sorted(out.items()))


def _result_hash_payload(result: Step208PaperTradingCandidateRegistryResult) -> Dict[str, Any]:
    payload = result.to_dict()
    payload.pop("result_sha256", None)
    return payload


def _render_markdown(result: Step208PaperTradingCandidateRegistryResult, candidates: List[PaperTradingCandidate]) -> str:
    lines = [
        "# Step208 v5 Paper Trading Candidate Registry",
        "",
        "This registry records strategies eligible for paper-trading observation only.",
        "It does not enable paper order execution, auto-promotion, or live trading.",
        "",
        "## Summary",
        f"- candidate_count: {result.candidate_count}",
        f"- registry_review_count: {result.registry_review_count}",
        f"- registry_watchlist_count: {result.registry_watchlist_count}",
        f"- registry_blocked_count: {result.registry_blocked_count}",
        f"- paper_tracking_enabled: {result.paper_tracking_enabled}",
        f"- paper_trade_execution_enabled: {result.paper_trade_execution_enabled}",
        f"- auto_strategy_promotion: {result.auto_strategy_promotion}",
        f"- live_order_executed: {result.live_order_executed}",
        "",
        "## Candidates",
    ]
    for c in candidates:
        lines.extend([
            "",
            f"### {c.registry_id} - {c.comparison_group}",
            f"- status: {c.registry_status}",
            f"- timeframe: {c.timeframe}",
            f"- side: {c.side}",
            f"- rr: {c.rr}",
            f"- permission_mode: {c.permission_mode}",
            f"- expanded_oos_score: {c.expanded_oos_score}",
            f"- blockers: {', '.join(c.blockers) if c.blockers else 'NO_BLOCKER'}",
        ])
    return "\n".join(lines) + "\n"


def execute_paper_trading_candidate_registry(root: str | Path, *, write_output: bool = True) -> Step208PaperTradingCandidateRegistryResult:
    root_path = Path(root).resolve()
    step207_path = root_path / "storage/latest/step207_expanded_oos_validation_latest.json"
    summaries = _load_step207_summaries(root_path)
    candidates = _build_candidates(summaries)
    registry_json = root_path / "data/reports/step208_paper_trading_candidate_registry.json"
    registry_csv = root_path / "data/reports/step208_paper_trading_candidate_registry.csv"
    markdown = root_path / "data/reports/step208_paper_trading_candidate_registry_report.md"
    latest = root_path / "storage/latest/step208_paper_trading_candidate_registry_latest.json"

    result = Step208PaperTradingCandidateRegistryResult(
        status=STEP208_STATUS_OK,
        root=str(root_path),
        source_step207_result_path=str(step207_path),
        candidate_count=len(candidates),
        registry_review_count=sum(1 for c in candidates if c.registry_status == "PAPER_CANDIDATE_REVIEW_ONLY"),
        registry_watchlist_count=sum(1 for c in candidates if c.registry_status == "PAPER_CANDIDATE_WATCHLIST"),
        registry_blocked_count=sum(1 for c in candidates if c.registry_status == "PAPER_CANDIDATE_BLOCKED"),
        registry_json_path=str(registry_json),
        registry_csv_path=str(registry_csv),
        registry_markdown_path=str(markdown),
        latest_result_path=str(latest),
        paper_candidate_registry_created=True,
        paper_tracking_enabled=bool(candidates),
        paper_trade_execution_enabled=False,
        auto_strategy_promotion=False,
        external_api_call_performed=False,
        live_order_executed=False,
        real_adapter_call_performed=False,
        telegram_real_send=False,
        production_cutover_executable=False,
        live_mode_enable_allowed=False,
        candidates=[c.to_dict() for c in candidates],
        blocker_summary=_blocker_summary(candidates),
    )
    result.result_sha256 = _sha256_text(_canonical_json(_result_hash_payload(result)))
    if write_output:
        _write_json(registry_json, {"candidates": [c.to_dict() for c in candidates]})
        _write_csv(registry_csv, [c.to_dict() for c in candidates])
        markdown.parent.mkdir(parents=True, exist_ok=True)
        markdown.write_text(_render_markdown(result, candidates), encoding="utf-8")
        _write_json(latest, result.to_dict())
    return result


def validate_paper_trading_candidate_registry(root: str | Path) -> Step208ValidationResult:
    root_path = Path(root).resolve()
    result_path = root_path / "storage/latest/step208_paper_trading_candidate_registry_latest.json"
    if not result_path.exists():
        execute_paper_trading_candidate_registry(root_path, write_output=True)
    payload = _load_json(result_path)
    expected = payload.get("result_sha256", "")
    actual = _sha256_text(_canonical_json({k: v for k, v in payload.items() if k != "result_sha256"}))
    checks = {
        "result_hash_valid": bool(expected) and expected == actual,
        "source_step207_present": Path(payload.get("source_step207_result_path", "")).exists(),
        "registry_json_exists": Path(payload.get("registry_json_path", "")).exists(),
        "registry_csv_exists": Path(payload.get("registry_csv_path", "")).exists(),
        "registry_markdown_exists": Path(payload.get("registry_markdown_path", "")).exists(),
        "candidates_present": int(payload.get("candidate_count", 0)) > 0,
        "paper_tracking_enabled": payload.get("paper_tracking_enabled") is True,
        "no_paper_trade_execution": payload.get("paper_trade_execution_enabled") is False,
        "no_auto_promotion": payload.get("auto_strategy_promotion") is False,
        "no_external_api_calls": payload.get("external_api_call_performed") is False,
        "no_live_side_effects": payload.get("live_order_executed") is False and payload.get("real_adapter_call_performed") is False and payload.get("telegram_real_send") is False,
    }
    failures = [name for name, ok in checks.items() if not ok]
    return Step208ValidationResult(
        status=STEP208_VALIDATION_OK if not failures else "STEP208_V5_PAPER_TRADING_CANDIDATE_REGISTRY_VALIDATION_FAILED",
        result_path=str(result_path),
        blocking_failure_count=len(failures),
        blocking_failures=failures,
        **checks,
    )
