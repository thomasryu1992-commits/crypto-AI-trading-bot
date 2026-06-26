from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Sequence

STEP201_STRATEGY_PLAN_STATUS_OK = "STEP201_V5_STRATEGY_BACKTEST_REVALIDATION_PLAN_OK"
STEP201_STRATEGY_PLAN_VALIDATION_OK = "STEP201_V5_STRATEGY_BACKTEST_REVALIDATION_PLAN_VALIDATION_OK"

DEFAULT_TIMEFRAMES = ["15m", "1h", "4h"]
DEFAULT_RR_VALUES = [2.0, 2.5, 3.0, 4.0]
DEFAULT_PERMISSION_MODES = ["price_structure_only", "research_signal_v2_permission_gate"]
DEFAULT_SIDES = ["LONG", "SHORT"]

REQUIRED_METRICS = [
    "total_trades",
    "win_rate",
    "expectancy_r",
    "profit_factor",
    "max_drawdown_pct",
    "average_r",
    "mfe_r",
    "mae_r",
    "trade_frequency_per_day",
    "by_side",
    "by_market_regime",
]


@dataclass(frozen=True)
class StrategyValidationExperiment:
    experiment_id: str
    timeframe: str
    rr: float
    side: str
    permission_mode: str
    research_signal_enabled: bool
    permission_gate_enabled: bool
    required_metrics: List[str]
    minimum_trade_count: int
    comparison_group: str
    status: str = "PLANNED"

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


@dataclass
class StrategyBacktestRevalidationPlanResult:
    status: str
    root: str
    plan_path: str
    json_path: str
    markdown_path: str
    scope: str
    timeframes: List[str]
    rr_values: List[float]
    permission_modes: List[str]
    sides: List[str]
    available_price_timeframes: List[str]
    available_feature_files: List[str]
    experiment_count: int
    comparison_groups: List[str]
    required_metrics: List[str]
    experiments: List[Dict[str, object]]
    acceptance_criteria: List[str]
    backtest_execution_performed: bool
    live_order_executed: bool
    real_adapter_call_performed: bool
    telegram_real_send: bool
    auto_live_apply: bool
    timestamp_utc: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    result_sha256: str = ""

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


@dataclass
class StrategyBacktestRevalidationPlanValidationResult:
    status: str
    result_path: str
    result_hash_valid: bool
    markdown_exists: bool
    has_rr_grid: bool
    has_permission_gate_comparison: bool
    has_long_and_short: bool
    has_required_metrics: bool
    no_backtest_execution: bool
    no_live_side_effects: bool
    blocking_failure_count: int
    blocking_failures: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


def _canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _write_json(path: Path, payload: Dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True), encoding="utf-8")


def _result_hash_payload(result: StrategyBacktestRevalidationPlanResult) -> Dict[str, object]:
    payload = result.to_dict()
    payload.pop("result_sha256", None)
    return payload


def _detect_price_timeframes(root: Path) -> List[str]:
    base = root / "data/price_data/BINANCE_BTCUSDT_P"
    found: List[str] = []
    if not base.exists():
        return found
    mapping = {
        "btcusdtp_5m.csv": "5m",
        "btcusdtp_15m.csv": "15m",
        "btcusdtp_1h.csv": "1h",
        "btcusdtp_4h.csv": "4h",
        "btcusdtp_1d.csv": "1d",
        "btcusdtp_3d.csv": "3d",
        "btcusdtp_1w.csv": "1w",
        "btcusdtp_1m.csv": "1M",
    }
    for filename, timeframe in mapping.items():
        if (base / filename).exists():
            found.append(timeframe)
    return found


def _detect_feature_files(root: Path) -> List[str]:
    candidates = [
        root / "research_feature_matrix.csv",
        root / "extra_derivatives_features.csv",
        root / "binance_derivatives_features.csv",
        root / "stablecoin_liquidity_features.csv",
        root / "storage/latest/research_signal.json",
        root / "storage/latest/additional_feature_snapshot.json",
        root / "storage/latest/research_snapshot.json",
    ]
    return [str(path.relative_to(root)) for path in candidates if path.exists()]


def build_strategy_validation_experiments(
    *,
    timeframes: Sequence[str] = DEFAULT_TIMEFRAMES,
    rr_values: Sequence[float] = DEFAULT_RR_VALUES,
    permission_modes: Sequence[str] = DEFAULT_PERMISSION_MODES,
    sides: Sequence[str] = DEFAULT_SIDES,
) -> List[StrategyValidationExperiment]:
    experiments: List[StrategyValidationExperiment] = []
    idx = 1
    for timeframe in timeframes:
        for rr in rr_values:
            for side in sides:
                for mode in permission_modes:
                    research_enabled = mode == "research_signal_v2_permission_gate"
                    comparison_group = f"{timeframe}_RR{rr:g}_{side}"
                    experiments.append(
                        StrategyValidationExperiment(
                            experiment_id=f"BTX-{idx:04d}",
                            timeframe=str(timeframe),
                            rr=float(rr),
                            side=str(side),
                            permission_mode=str(mode),
                            research_signal_enabled=research_enabled,
                            permission_gate_enabled=research_enabled,
                            required_metrics=list(REQUIRED_METRICS),
                            minimum_trade_count=30 if timeframe in {"15m", "1h"} else 15,
                            comparison_group=comparison_group,
                        )
                    )
                    idx += 1
    return experiments


def render_strategy_backtest_revalidation_plan_markdown(result: StrategyBacktestRevalidationPlanResult) -> str:
    lines: List[str] = []
    lines.append("# Step201 v5 Strategy Backtest Revalidation Plan")
    lines.append("")
    lines.append("## Status")
    lines.append(f"- Status: `{result.status}`")
    lines.append(f"- Scope: `{result.scope}`")
    lines.append(f"- Experiment count: {result.experiment_count}")
    lines.append(f"- Timeframes: {', '.join(result.timeframes)}")
    lines.append(f"- RR values: {', '.join(str(v) for v in result.rr_values)}")
    lines.append(f"- Permission modes: {', '.join(result.permission_modes)}")
    lines.append("")
    lines.append("## Available data detected")
    lines.append(f"- Price timeframes: {', '.join(result.available_price_timeframes) if result.available_price_timeframes else 'none'}")
    lines.append(f"- Feature files: {', '.join(result.available_feature_files) if result.available_feature_files else 'none'}")
    lines.append("")
    lines.append("## Required comparison")
    lines.append("Each comparison group must compare `price_structure_only` vs `research_signal_v2_permission_gate` under the same timeframe, RR, and side.")
    lines.append("")
    lines.append("## Required metrics")
    for metric in result.required_metrics:
        lines.append(f"- {metric}")
    lines.append("")
    lines.append("## Acceptance criteria")
    for criterion in result.acceptance_criteria:
        lines.append(f"- {criterion}")
    lines.append("")
    lines.append("## First 8 planned experiments")
    for exp in result.experiments[:8]:
        lines.append(f"- `{exp['experiment_id']}` {exp['timeframe']} RR {exp['rr']} {exp['side']} / {exp['permission_mode']}")
    lines.append("")
    lines.append("## Safety boundary")
    lines.append(f"- backtest_execution_performed: {result.backtest_execution_performed}")
    lines.append(f"- live_order_executed: {result.live_order_executed}")
    lines.append(f"- real_adapter_call_performed: {result.real_adapter_call_performed}")
    lines.append(f"- telegram_real_send: {result.telegram_real_send}")
    return "\n".join(lines) + "\n"


def build_strategy_backtest_revalidation_plan(root: str | Path, *, write_output: bool = True) -> StrategyBacktestRevalidationPlanResult:
    root_path = Path(root).resolve()
    experiments = build_strategy_validation_experiments()
    comparison_groups = sorted({exp.comparison_group for exp in experiments})
    plan_path = root_path / "STEP201_V5_STRATEGY_BACKTEST_REVALIDATION_PLAN.md"
    json_path = root_path / "storage/latest/step201_strategy_backtest_revalidation_plan_latest.json"
    markdown_path = root_path / "data/reports/step201_strategy_backtest_revalidation_plan.md"
    result = StrategyBacktestRevalidationPlanResult(
        status=STEP201_STRATEGY_PLAN_STATUS_OK,
        root=str(root_path),
        plan_path=str(plan_path),
        json_path=str(json_path),
        markdown_path=str(markdown_path),
        scope="plan_only_no_backtest_execution",
        timeframes=list(DEFAULT_TIMEFRAMES),
        rr_values=list(DEFAULT_RR_VALUES),
        permission_modes=list(DEFAULT_PERMISSION_MODES),
        sides=list(DEFAULT_SIDES),
        available_price_timeframes=_detect_price_timeframes(root_path),
        available_feature_files=_detect_feature_files(root_path),
        experiment_count=len(experiments),
        comparison_groups=comparison_groups,
        required_metrics=list(REQUIRED_METRICS),
        experiments=[exp.to_dict() for exp in experiments],
        acceptance_criteria=[
            "Baseline and ResearchSignal-permission-gated mode must be compared within the same comparison group.",
            "A configuration with fewer than the minimum trade count is not eligible for live-paper candidate promotion.",
            "Candidate selection must consider expectancy R, drawdown, profit factor, and trade frequency together, not win rate alone.",
            "Long and short performance must be reviewed separately before enabling either side.",
            "No live execution, live adapter call, Telegram real send, or automatic strategy promotion is allowed in this planning step.",
        ],
        backtest_execution_performed=False,
        live_order_executed=False,
        real_adapter_call_performed=False,
        telegram_real_send=False,
        auto_live_apply=False,
    )
    result.result_sha256 = _sha256_text(_canonical_json(_result_hash_payload(result)))
    if write_output:
        payload = result.to_dict()
        _write_json(json_path, payload)
        _write_json(root_path / "data/reports/step201_strategy_backtest_revalidation_plan.json", payload)
        markdown = render_strategy_backtest_revalidation_plan_markdown(result)
        plan_path.write_text(markdown, encoding="utf-8")
        markdown_path.parent.mkdir(parents=True, exist_ok=True)
        markdown_path.write_text(markdown, encoding="utf-8")
    return result


def validate_strategy_backtest_revalidation_plan(path: str | Path) -> StrategyBacktestRevalidationPlanValidationResult:
    result_path = Path(path)
    failures: List[str] = []
    try:
        data = json.loads(result_path.read_text(encoding="utf-8"))
    except Exception as exc:
        return StrategyBacktestRevalidationPlanValidationResult(
            status="STEP201_V5_STRATEGY_BACKTEST_REVALIDATION_PLAN_VALIDATION_FAILED",
            result_path=str(result_path),
            result_hash_valid=False,
            markdown_exists=False,
            has_rr_grid=False,
            has_permission_gate_comparison=False,
            has_long_and_short=False,
            has_required_metrics=False,
            no_backtest_execution=False,
            no_live_side_effects=False,
            blocking_failure_count=1,
            blocking_failures=[f"unreadable_result:{exc}"],
        )
    given_hash = str(data.get("result_sha256") or "")
    payload = dict(data)
    payload.pop("result_sha256", None)
    result_hash_valid = given_hash == _sha256_text(_canonical_json(payload))
    if not result_hash_valid:
        failures.append("result_hash_invalid")
    rr_values = set(float(v) for v in data.get("rr_values", []))
    has_rr_grid = {2.0, 2.5, 3.0, 4.0}.issubset(rr_values)
    if not has_rr_grid:
        failures.append("rr_grid_incomplete")
    experiments = [exp for exp in data.get("experiments", []) if isinstance(exp, dict)]
    modes = {exp.get("permission_mode") for exp in experiments}
    has_permission_comparison = {"price_structure_only", "research_signal_v2_permission_gate"}.issubset(modes)
    if not has_permission_comparison:
        failures.append("permission_gate_comparison_missing")
    sides = {exp.get("side") for exp in experiments}
    has_sides = {"LONG", "SHORT"}.issubset(sides)
    if not has_sides:
        failures.append("long_short_missing")
    metrics = set(data.get("required_metrics", []))
    has_required_metrics = {"win_rate", "expectancy_r", "profit_factor", "max_drawdown_pct", "mfe_r", "mae_r"}.issubset(metrics)
    if not has_required_metrics:
        failures.append("required_metrics_missing")
    no_backtest_execution = data.get("backtest_execution_performed") is False
    if not no_backtest_execution:
        failures.append("backtest_executed_unexpectedly")
    no_live_side_effects = (
        data.get("live_order_executed") is False
        and data.get("real_adapter_call_performed") is False
        and data.get("telegram_real_send") is False
        and data.get("auto_live_apply") is False
    )
    if not no_live_side_effects:
        failures.append("live_side_effect_detected")
    markdown_exists = Path(str(data.get("markdown_path") or "")).exists()
    if not markdown_exists:
        failures.append("markdown_missing")
    status = STEP201_STRATEGY_PLAN_VALIDATION_OK if not failures else "STEP201_V5_STRATEGY_BACKTEST_REVALIDATION_PLAN_VALIDATION_FAILED"
    return StrategyBacktestRevalidationPlanValidationResult(
        status=status,
        result_path=str(result_path),
        result_hash_valid=result_hash_valid,
        markdown_exists=markdown_exists,
        has_rr_grid=has_rr_grid,
        has_permission_gate_comparison=has_permission_comparison,
        has_long_and_short=has_sides,
        has_required_metrics=has_required_metrics,
        no_backtest_execution=no_backtest_execution,
        no_live_side_effects=no_live_side_effects,
        blocking_failure_count=len(failures),
        blocking_failures=failures,
    )
