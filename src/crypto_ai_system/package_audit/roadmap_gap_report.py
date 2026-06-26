from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Sequence

STEP201_ROADMAP_STATUS_OK = "STEP201_V5_ROADMAP_GAP_REPORT_OK"
STEP201_ROADMAP_VALIDATION_OK = "STEP201_V5_ROADMAP_GAP_REPORT_VALIDATION_OK"
STEP201_SCOPE = "priority_1_gap_report_and_priority_3_strategy_backtest_revalidation"


@dataclass(frozen=True)
class RoadmapGapItem:
    gap_id: str
    priority: int
    area: str
    title: str
    current_state: str
    required_next_action: str
    acceptance_criteria: List[str]
    blocking_live_cutover: bool
    blocking_strategy_validation: bool
    suggested_step: str

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


@dataclass
class V5RoadmapGapReportResult:
    status: str
    root: str
    scope: str
    report_path: str
    json_path: str
    markdown_path: str
    milestone_reference: str
    priority_focus: List[str]
    total_gap_items: int
    live_cutover_blockers: int
    strategy_validation_blockers: int
    priority_1_items: int
    priority_3_items: int
    recommended_next_steps: List[str]
    gap_items: List[Dict[str, object]]
    production_cutover_executable: bool
    live_mode_enable_allowed: bool
    actual_cutover_executed: bool
    actual_live_mode_enabled: bool
    live_order_executed: bool
    real_adapter_call_performed: bool
    telegram_real_send: bool
    auto_live_apply: bool
    auto_recovery_execute: bool
    timestamp_utc: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    result_sha256: str = ""

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


@dataclass
class V5RoadmapGapReportValidationResult:
    status: str
    result_path: str
    result_hash_valid: bool
    markdown_exists: bool
    has_priority_1_gap_report: bool
    has_priority_3_strategy_backtest: bool
    live_cutover_still_blocked: bool
    no_live_side_effects: bool
    blocking_failure_count: int
    blocking_failures: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


def _canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _result_hash_payload(result: V5RoadmapGapReportResult) -> Dict[str, object]:
    payload = result.to_dict()
    payload.pop("result_sha256", None)
    return payload


def _write_json(path: Path, payload: Dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True), encoding="utf-8")


def _detect_milestone_reference(root: Path) -> str:
    latest = root / "storage/latest/step200_v5_milestone_snapshot_audit_latest.json"
    if latest.exists():
        try:
            data = json.loads(latest.read_text(encoding="utf-8"))
            return str(data.get("readiness_status") or "STEP200_SNAPSHOT_PRESENT")
        except Exception:
            return "STEP200_SNAPSHOT_PRESENT_UNREADABLE"
    return "STEP200_SNAPSHOT_NOT_FOUND"


def _base_gap_items() -> List[RoadmapGapItem]:
    return [
        RoadmapGapItem(
            gap_id="GAP-P1-001",
            priority=1,
            area="live_cutover_gap_report",
            title="Separate remaining live-cutover blockers from completed v5 dry-run architecture",
            current_state="Step200 confirms review-ready architecture but actual cutover and live mode remain blocked.",
            required_next_action="Maintain a canonical remaining-gap report that classifies blockers into API validation, strategy validation, operations, deployment, and live execution.",
            acceptance_criteria=[
                "Every blocker has owner-ready acceptance criteria.",
                "No item implies live trading can start before API, strategy, and paper validation are complete.",
                "Report is generated as both JSON and Markdown.",
            ],
            blocking_live_cutover=True,
            blocking_strategy_validation=False,
            suggested_step="Step201",
        ),
        RoadmapGapItem(
            gap_id="GAP-P1-002",
            priority=1,
            area="real_api_validation",
            title="Validate live API schemas before any adapter can influence production decisions",
            current_state="Collectors/adapters exist structurally, but real response schema drift and rate-limit behavior remain unproven.",
            required_next_action="Run real-response validation for Binance Futures, DefiLlama, Coin Metrics, Farside CSV, Hyperliquid, StandX, and Extended.",
            acceptance_criteria=[
                "Timestamp normalization validated for every source.",
                "Missing optional fields default to neutral scoring.",
                "External API failures never stop the whole system.",
                "Price data remains the only hard-required source.",
            ],
            blocking_live_cutover=True,
            blocking_strategy_validation=True,
            suggested_step="Step202 or Step203",
        ),
        RoadmapGapItem(
            gap_id="GAP-P1-003",
            priority=1,
            area="operator_live_readiness",
            title="Confirm operator identity, secrets, venue credentials, and Telegram routing in local-only production environment",
            current_state="Secrets policy, lockbox, and final gate exist, but real local-only credentials have not been validated in a production host.",
            required_next_action="Run local-only production readiness with real secrets outside release ZIP and verify no secret leakage.",
            acceptance_criteria=[
                "Release ZIP contains no secrets or operator allowlist.",
                "Local-only credentials are loaded only from explicitly approved paths.",
                "Operator allowlist and emergency phrases are validated without storing raw secrets.",
            ],
            blocking_live_cutover=True,
            blocking_strategy_validation=False,
            suggested_step="After API validation and paper trading",
        ),
        RoadmapGapItem(
            gap_id="GAP-P3-001",
            priority=3,
            area="strategy_backtest_revalidation",
            title="Rebuild strategy validation around RR, timeframe, direction, and permission-gate comparisons",
            current_state="Backtest engine and parameter sweep exist, but the v5 ResearchSignal/permission gate effect needs a focused matrix.",
            required_next_action="Generate a canonical strategy validation matrix for RR 2.0/2.5/3.0/4.0 across 15m/1h/4h and permission-gate modes.",
            acceptance_criteria=[
                "Compare baseline price-structure-only vs ResearchSignal permission-gated mode.",
                "Report win rate, expectancy R, profit factor, max drawdown, trade frequency, MFE, MAE, and side/regime performance.",
                "Flag configurations with too few trades as statistically weak.",
            ],
            blocking_live_cutover=True,
            blocking_strategy_validation=True,
            suggested_step="Step201",
        ),
        RoadmapGapItem(
            gap_id="GAP-P3-002",
            priority=3,
            area="paper_trading_validation",
            title="Run long-duration paper trading after backtest candidates are selected",
            current_state="Paper/shadow components exist, but a 2-4 week live-market paper run has not been completed.",
            required_next_action="Select candidate configurations from the backtest matrix and run paper trading with full event/audit capture.",
            acceptance_criteria=[
                "At least 2 weeks of paper signals captured.",
                "Every signal has hypothetical entry, SL, TP, permission decision, and outcome.",
                "Operator kill/recover/venue disable commands are rehearsed without live mutation.",
            ],
            blocking_live_cutover=True,
            blocking_strategy_validation=True,
            suggested_step="After strategy matrix execution",
        ),
        RoadmapGapItem(
            gap_id="GAP-P3-003",
            priority=3,
            area="research_signal_weight_calibration",
            title="Calibrate ResearchSignal weights against historical BTC outcomes",
            current_state="ResearchSignal v2 score categories exist, but weights and thresholds are not yet proven by market regime.",
            required_next_action="Measure score bucket forward returns and permission-gate contribution by trend/range/high-volatility regimes.",
            acceptance_criteria=[
                "ResearchSignal improves drawdown or expectancy versus baseline.",
                "Risk-level thresholds are documented and regression tested.",
                "Neutral/missing optional data remains neutral and does not produce hidden bias.",
            ],
            blocking_live_cutover=True,
            blocking_strategy_validation=True,
            suggested_step="After initial strategy matrix results",
        ),
    ]


def render_v5_roadmap_gap_report_markdown(result: V5RoadmapGapReportResult) -> str:
    lines: List[str] = []
    lines.append("# Step201 v5 Roadmap Closure + Remaining Live-Cutover Gap Report")
    lines.append("")
    lines.append("## Status")
    lines.append(f"- Status: `{result.status}`")
    lines.append(f"- Scope: `{result.scope}`")
    lines.append(f"- Milestone reference: `{result.milestone_reference}`")
    lines.append(f"- Total gap items: {result.total_gap_items}")
    lines.append(f"- Live-cutover blockers: {result.live_cutover_blockers}")
    lines.append(f"- Strategy-validation blockers: {result.strategy_validation_blockers}")
    lines.append("")
    lines.append("## Priority focus")
    for focus in result.priority_focus:
        lines.append(f"- {focus}")
    lines.append("")
    lines.append("## Remaining gaps")
    for item in result.gap_items:
        lines.append(f"### {item['gap_id']} — {item['title']}")
        lines.append(f"- Priority: {item['priority']}")
        lines.append(f"- Area: `{item['area']}`")
        lines.append(f"- Current state: {item['current_state']}")
        lines.append(f"- Required next action: {item['required_next_action']}")
        lines.append(f"- Blocking live cutover: {item['blocking_live_cutover']}")
        lines.append(f"- Blocking strategy validation: {item['blocking_strategy_validation']}")
        lines.append("- Acceptance criteria:")
        for criterion in item.get("acceptance_criteria", []):
            lines.append(f"  - {criterion}")
        lines.append("")
    lines.append("## Recommended next steps")
    for step in result.recommended_next_steps:
        lines.append(f"- {step}")
    lines.append("")
    lines.append("## Safety boundary")
    lines.append(f"- production_cutover_executable: {result.production_cutover_executable}")
    lines.append(f"- live_mode_enable_allowed: {result.live_mode_enable_allowed}")
    lines.append(f"- actual_cutover_executed: {result.actual_cutover_executed}")
    lines.append(f"- actual_live_mode_enabled: {result.actual_live_mode_enabled}")
    lines.append(f"- live_order_executed: {result.live_order_executed}")
    lines.append(f"- real_adapter_call_performed: {result.real_adapter_call_performed}")
    lines.append(f"- telegram_real_send: {result.telegram_real_send}")
    return "\n".join(lines) + "\n"


def build_v5_roadmap_gap_report(root: str | Path, *, write_output: bool = True) -> V5RoadmapGapReportResult:
    root_path = Path(root).resolve()
    gap_items = _base_gap_items()
    milestone_reference = _detect_milestone_reference(root_path)
    recommended = [
        "Step201: generate canonical live-cutover gap report and strategy validation matrix.",
        "Step202: validate real API schemas and failure behavior before live-source usage.",
        "Step203: execute backtest matrix and compare permission-gate ON/OFF performance.",
        "Step204: select paper-trading candidates only after backtest evidence is acceptable.",
    ]
    report_path = root_path / "STEP201_V5_ROADMAP_GAP_STRATEGY_REVALIDATION_REPORT.md"
    json_path = root_path / "storage/latest/step201_v5_roadmap_gap_report_latest.json"
    markdown_path = root_path / "data/reports/step201_v5_roadmap_gap_report.md"
    result = V5RoadmapGapReportResult(
        status=STEP201_ROADMAP_STATUS_OK,
        root=str(root_path),
        scope=STEP201_SCOPE,
        report_path=str(report_path),
        json_path=str(json_path),
        markdown_path=str(markdown_path),
        milestone_reference=milestone_reference,
        priority_focus=[
            "Priority 1: Remaining live-cutover gap report",
            "Priority 3: Strategy backtest / ResearchSignal permission-gate revalidation",
        ],
        total_gap_items=len(gap_items),
        live_cutover_blockers=sum(1 for item in gap_items if item.blocking_live_cutover),
        strategy_validation_blockers=sum(1 for item in gap_items if item.blocking_strategy_validation),
        priority_1_items=sum(1 for item in gap_items if item.priority == 1),
        priority_3_items=sum(1 for item in gap_items if item.priority == 3),
        recommended_next_steps=recommended,
        gap_items=[item.to_dict() for item in gap_items],
        production_cutover_executable=False,
        live_mode_enable_allowed=False,
        actual_cutover_executed=False,
        actual_live_mode_enabled=False,
        live_order_executed=False,
        real_adapter_call_performed=False,
        telegram_real_send=False,
        auto_live_apply=False,
        auto_recovery_execute=False,
    )
    result.result_sha256 = _sha256_text(_canonical_json(_result_hash_payload(result)))
    if write_output:
        payload = result.to_dict()
        _write_json(json_path, payload)
        _write_json(root_path / "data/reports/step201_v5_roadmap_gap_report.json", payload)
        markdown = render_v5_roadmap_gap_report_markdown(result)
        report_path.write_text(markdown, encoding="utf-8")
        markdown_path.parent.mkdir(parents=True, exist_ok=True)
        markdown_path.write_text(markdown, encoding="utf-8")
    return result


def validate_v5_roadmap_gap_report(path: str | Path) -> V5RoadmapGapReportValidationResult:
    result_path = Path(path)
    failures: List[str] = []
    try:
        data = json.loads(result_path.read_text(encoding="utf-8"))
    except Exception as exc:
        return V5RoadmapGapReportValidationResult(
            status="STEP201_V5_ROADMAP_GAP_REPORT_VALIDATION_FAILED",
            result_path=str(result_path),
            result_hash_valid=False,
            markdown_exists=False,
            has_priority_1_gap_report=False,
            has_priority_3_strategy_backtest=False,
            live_cutover_still_blocked=False,
            no_live_side_effects=False,
            blocking_failure_count=1,
            blocking_failures=[f"unreadable_result:{exc}"],
        )

    given_hash = str(data.get("result_sha256") or "")
    hash_payload = dict(data)
    hash_payload.pop("result_sha256", None)
    result_hash_valid = given_hash == _sha256_text(_canonical_json(hash_payload))
    if not result_hash_valid:
        failures.append("result_hash_invalid")
    gap_items = list(data.get("gap_items") or [])
    has_priority_1 = any(item.get("priority") == 1 and item.get("area") == "live_cutover_gap_report" for item in gap_items if isinstance(item, dict))
    has_priority_3 = any(item.get("priority") == 3 and item.get("area") == "strategy_backtest_revalidation" for item in gap_items if isinstance(item, dict))
    if not has_priority_1:
        failures.append("missing_priority_1_gap_report")
    if not has_priority_3:
        failures.append("missing_priority_3_strategy_backtest")
    live_blocked = data.get("production_cutover_executable") is False and data.get("live_mode_enable_allowed") is False
    if not live_blocked:
        failures.append("live_cutover_not_blocked")
    no_live_side_effects = (
        data.get("actual_cutover_executed") is False
        and data.get("actual_live_mode_enabled") is False
        and data.get("live_order_executed") is False
        and data.get("real_adapter_call_performed") is False
        and data.get("telegram_real_send") is False
        and data.get("auto_live_apply") is False
        and data.get("auto_recovery_execute") is False
    )
    if not no_live_side_effects:
        failures.append("live_side_effect_detected")
    markdown_exists = Path(str(data.get("markdown_path") or "")).exists()
    if not markdown_exists:
        failures.append("markdown_missing")
    status = STEP201_ROADMAP_VALIDATION_OK if not failures else "STEP201_V5_ROADMAP_GAP_REPORT_VALIDATION_FAILED"
    return V5RoadmapGapReportValidationResult(
        status=status,
        result_path=str(result_path),
        result_hash_valid=result_hash_valid,
        markdown_exists=markdown_exists,
        has_priority_1_gap_report=has_priority_1,
        has_priority_3_strategy_backtest=has_priority_3,
        live_cutover_still_blocked=live_blocked,
        no_live_side_effects=no_live_side_effects,
        blocking_failure_count=len(failures),
        blocking_failures=failures,
    )
