from pathlib import Path

from crypto_ai_system.backtest.walk_forward_validation import (
    STEP205_STATUS_OK,
    STEP205_VALIDATION_OK,
    execute_walk_forward_validation,
    validate_walk_forward_validation,
)


def test_step205_walk_forward_execution_outputs_review_rows():
    root = Path(__file__).resolve().parents[1]
    result = execute_walk_forward_validation(root, write_output=True)
    assert result.status == STEP205_STATUS_OK
    assert result.evaluated_candidate_count > 0
    assert result.walk_forward_execution_performed is True
    assert result.auto_strategy_promotion is False
    assert result.live_order_executed is False
    assert result.external_api_call_performed is False


def test_step205_walk_forward_has_train_and_test_metrics():
    root = Path(__file__).resolve().parents[1]
    result = execute_walk_forward_validation(root, write_output=True)
    rows = result.top_review_candidates
    assert rows
    assert all("train_expectancy_r" in row for row in rows)
    assert all("test_expectancy_r" in row for row in rows)
    assert all("test_total_trades" in row for row in rows)
    assert all(row["walk_forward_status"].startswith("WALK_FORWARD_") for row in rows)


def test_step205_validation_passes_and_preserves_safety():
    root = Path(__file__).resolve().parents[1]
    execute_walk_forward_validation(root, write_output=True)
    validation = validate_walk_forward_validation(root)
    assert validation.status == STEP205_VALIDATION_OK
    assert validation.result_hash_valid is True
    assert validation.no_auto_promotion is True
    assert validation.no_external_api_calls is True
    assert validation.no_live_side_effects is True
    assert validation.blocking_failure_count == 0
