from pathlib import Path

from crypto_ai_system.backtest.candidate_parameter_sensitivity import (
    STEP206_STATUS_OK,
    STEP206_VALIDATION_OK,
    execute_candidate_parameter_sensitivity,
    validate_candidate_parameter_sensitivity,
)


def test_step206_executes_parameter_sensitivity_matrix():
    root = Path(__file__).resolve().parents[1]
    result = execute_candidate_parameter_sensitivity(root, write_output=True, candidate_limit=5)
    assert result.status == STEP206_STATUS_OK
    assert result.evaluated_candidate_count == 5
    assert result.sensitivity_variant_count >= 15
    assert result.parameter_sensitivity_execution_performed is True
    assert result.auto_strategy_promotion is False


def test_step206_writes_reports_and_validates_hash():
    root = Path(__file__).resolve().parents[1]
    execute_candidate_parameter_sensitivity(root, write_output=True, candidate_limit=5)
    validation = validate_candidate_parameter_sensitivity(root)
    assert validation.status == STEP206_VALIDATION_OK
    assert validation.result_hash_valid is True
    assert validation.variant_json_exists is True
    assert validation.summary_csv_exists is True
    assert validation.has_parameter_variants is True


def test_step206_preserves_safety_boundaries():
    root = Path(__file__).resolve().parents[1]
    result = execute_candidate_parameter_sensitivity(root, write_output=True, candidate_limit=3)
    assert result.external_api_call_performed is False
    assert result.live_order_executed is False
    assert result.real_adapter_call_performed is False
    assert result.telegram_real_send is False
    assert result.production_cutover_executable is False
    assert result.live_mode_enable_allowed is False
