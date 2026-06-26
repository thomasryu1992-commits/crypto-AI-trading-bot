from pathlib import Path

from crypto_ai_system.backtest.expanded_oos_validation import (
    STEP207_STATUS_OK,
    STEP207_VALIDATION_OK,
    execute_expanded_oos_validation,
    validate_expanded_oos_validation,
)


def test_step207_executes_expanded_oos_validation():
    root = Path(__file__).resolve().parents[1]
    result = execute_expanded_oos_validation(root, write_output=True)
    assert result.status == STEP207_STATUS_OK
    assert result.evaluated_candidate_count > 0
    assert result.oos_window_result_count >= result.evaluated_candidate_count * 3
    assert result.regime_result_count >= result.evaluated_candidate_count * 2
    assert result.expanded_oos_execution_performed is True


def test_step207_preserves_safety_boundaries():
    root = Path(__file__).resolve().parents[1]
    result = execute_expanded_oos_validation(root, write_output=True)
    assert result.auto_strategy_promotion is False
    assert result.external_api_call_performed is False
    assert result.live_order_executed is False
    assert result.real_adapter_call_performed is False
    assert result.telegram_real_send is False
    assert result.production_cutover_executable is False
    assert result.live_mode_enable_allowed is False


def test_step207_validation_artifacts_exist():
    root = Path(__file__).resolve().parents[1]
    execute_expanded_oos_validation(root, write_output=True)
    validation = validate_expanded_oos_validation(root)
    assert validation.status == STEP207_VALIDATION_OK
    assert validation.result_hash_valid is True
    assert validation.window_json_exists is True
    assert validation.regime_json_exists is True
    assert validation.summary_csv_exists is True
    assert validation.summary_json_exists is True
    assert validation.markdown_report_exists is True
    assert validation.no_auto_promotion is True
