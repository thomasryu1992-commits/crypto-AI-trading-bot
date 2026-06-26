from __future__ import annotations

import json
from pathlib import Path

from src.crypto_ai_system.package_audit.roadmap_gap_report import (
    build_v5_roadmap_gap_report,
    render_v5_roadmap_gap_report_markdown,
    validate_v5_roadmap_gap_report,
)
from src.crypto_ai_system.backtest.strategy_validation_plan import (
    build_strategy_backtest_revalidation_plan,
    build_strategy_validation_experiments,
    render_strategy_backtest_revalidation_plan_markdown,
    validate_strategy_backtest_revalidation_plan,
)


def test_step201_builds_priority_1_gap_report_and_blocks_live_cutover() -> None:
    root = Path(__file__).resolve().parents[1]
    result = build_v5_roadmap_gap_report(root, write_output=True)

    assert result.status == "STEP201_V5_ROADMAP_GAP_REPORT_OK"
    assert result.priority_1_items >= 3
    assert result.priority_3_items >= 3
    assert result.live_cutover_blockers == result.total_gap_items
    assert result.strategy_validation_blockers >= 3
    assert any(item["area"] == "live_cutover_gap_report" for item in result.gap_items)
    assert any(item["area"] == "strategy_backtest_revalidation" for item in result.gap_items)
    assert result.production_cutover_executable is False
    assert result.live_mode_enable_allowed is False
    assert result.actual_cutover_executed is False
    assert result.actual_live_mode_enabled is False
    assert result.live_order_executed is False
    assert result.real_adapter_call_performed is False
    assert result.telegram_real_send is False
    assert len(result.result_sha256) == 64

    validation = validate_v5_roadmap_gap_report(result.json_path)
    assert validation.status == "STEP201_V5_ROADMAP_GAP_REPORT_VALIDATION_OK"
    assert validation.result_hash_valid is True
    assert validation.has_priority_1_gap_report is True
    assert validation.has_priority_3_strategy_backtest is True
    assert validation.live_cutover_still_blocked is True
    assert validation.no_live_side_effects is True
    assert validation.blocking_failure_count == 0


def test_step201_strategy_backtest_plan_has_rr_permission_and_side_matrix() -> None:
    root = Path(__file__).resolve().parents[1]
    plan = build_strategy_backtest_revalidation_plan(root, write_output=True)

    assert plan.status == "STEP201_V5_STRATEGY_BACKTEST_REVALIDATION_PLAN_OK"
    assert set(plan.rr_values) >= {2.0, 2.5, 3.0, 4.0}
    assert set(plan.permission_modes) == {"price_structure_only", "research_signal_v2_permission_gate"}
    assert set(plan.sides) == {"LONG", "SHORT"}
    assert set(plan.timeframes) == {"15m", "1h", "4h"}
    assert plan.experiment_count == 48
    assert len(plan.comparison_groups) == 24
    assert "win_rate" in plan.required_metrics
    assert "expectancy_r" in plan.required_metrics
    assert "profit_factor" in plan.required_metrics
    assert "max_drawdown_pct" in plan.required_metrics
    assert "mfe_r" in plan.required_metrics
    assert "mae_r" in plan.required_metrics
    assert plan.backtest_execution_performed is False
    assert plan.live_order_executed is False
    assert plan.real_adapter_call_performed is False
    assert plan.telegram_real_send is False

    validation = validate_strategy_backtest_revalidation_plan(plan.json_path)
    assert validation.status == "STEP201_V5_STRATEGY_BACKTEST_REVALIDATION_PLAN_VALIDATION_OK"
    assert validation.result_hash_valid is True
    assert validation.has_rr_grid is True
    assert validation.has_permission_gate_comparison is True
    assert validation.has_long_and_short is True
    assert validation.has_required_metrics is True
    assert validation.no_backtest_execution is True
    assert validation.no_live_side_effects is True
    assert validation.blocking_failure_count == 0


def test_step201_markdown_outputs_are_operator_readable() -> None:
    root = Path(__file__).resolve().parents[1]
    gap = build_v5_roadmap_gap_report(root, write_output=False)
    strategy = build_strategy_backtest_revalidation_plan(root, write_output=False)

    gap_md = render_v5_roadmap_gap_report_markdown(gap)
    strategy_md = render_strategy_backtest_revalidation_plan_markdown(strategy)

    assert "# Step201 v5 Roadmap Closure" in gap_md
    assert "Priority 1" in gap_md
    assert "Priority 3" in gap_md
    assert "production_cutover_executable: False" in gap_md
    assert "# Step201 v5 Strategy Backtest Revalidation Plan" in strategy_md
    assert "price_structure_only" in strategy_md
    assert "research_signal_v2_permission_gate" in strategy_md
    assert "backtest_execution_performed: False" in strategy_md


def test_step201_validation_fails_on_mutated_live_flag() -> None:
    root = Path(__file__).resolve().parents[1]
    result = build_v5_roadmap_gap_report(root, write_output=True)
    path = Path(result.json_path)
    data = json.loads(path.read_text(encoding="utf-8"))
    data["live_order_executed"] = True
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

    validation = validate_v5_roadmap_gap_report(path)
    assert validation.status == "STEP201_V5_ROADMAP_GAP_REPORT_VALIDATION_FAILED"
    assert validation.no_live_side_effects is False
    assert "live_side_effect_detected" in validation.blocking_failures


def test_step201_experiment_builder_is_deterministic() -> None:
    first = build_strategy_validation_experiments()
    second = build_strategy_validation_experiments()
    assert [x.to_dict() for x in first] == [x.to_dict() for x in second]
    assert first[0].experiment_id == "BTX-0001"
    assert first[-1].experiment_id == "BTX-0048"
