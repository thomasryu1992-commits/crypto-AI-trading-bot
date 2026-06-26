from pathlib import Path

import pytest

from crypto_ai_system.backtest.strategy_matrix_execution import (
    STEP203_STATUS_OK,
    STEP203_VALIDATION_OK,
    execute_strategy_backtest_matrix,
    validate_strategy_backtest_matrix,
)


@pytest.fixture(scope="module")
def step203_result():
    root = Path.cwd()
    return execute_strategy_backtest_matrix(root, write_output=True)


def test_step203_executes_full_strategy_matrix(step203_result):
    result = step203_result
    assert result.status == STEP203_STATUS_OK
    assert result.experiment_count == 48
    assert result.comparison_group_count == 24
    assert result.executed_backtest_count == 48
    assert result.valid_comparison_count == 24
    assert result.backtest_execution_performed is True
    assert result.external_api_call_performed is False
    assert result.live_order_executed is False
    assert result.telegram_real_send is False


def test_step203_outputs_metrics_and_comparisons(step203_result):
    result = step203_result
    assert Path(result.metrics_csv_path).exists()
    assert Path(result.metrics_json_path).exists()
    assert Path(result.comparison_json_path).exists()
    assert Path(result.markdown_report_path).exists()
    assert len(result.top_candidates) > 0
    assert {"price_structure_only", "research_signal_v2_permission_gate"}.issubset(set(result.permission_modes))
    assert set(result.sides) == {"LONG", "SHORT"}


def test_step203_validation_confirms_safety_boundaries(step203_result):
    root = Path.cwd()
    validation = validate_strategy_backtest_matrix(root)
    assert validation.status == STEP203_VALIDATION_OK
    assert validation.result_hash_valid is True
    assert validation.has_48_experiments is True
    assert validation.has_24_comparison_groups is True
    assert validation.has_permission_gate_comparison is True
    assert validation.backtest_execution_performed is True
    assert validation.no_external_api_calls is True
    assert validation.no_live_side_effects is True
    assert validation.blocking_failure_count == 0
