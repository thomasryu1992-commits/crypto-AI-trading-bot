from pathlib import Path

from crypto_ai_system.backtest.paper_trading_candidate_registry import (
    STEP208_STATUS_OK,
    STEP208_VALIDATION_OK,
    execute_paper_trading_candidate_registry,
    validate_paper_trading_candidate_registry,
)


def test_step208_creates_paper_candidate_registry():
    root = Path(__file__).resolve().parents[1]
    result = execute_paper_trading_candidate_registry(root, write_output=True)
    assert result.status == STEP208_STATUS_OK
    assert result.candidate_count > 0
    assert result.paper_candidate_registry_created is True
    assert result.paper_tracking_enabled is True


def test_step208_does_not_enable_paper_or_live_execution():
    root = Path(__file__).resolve().parents[1]
    result = execute_paper_trading_candidate_registry(root, write_output=True)
    assert result.paper_trade_execution_enabled is False
    assert result.auto_strategy_promotion is False
    assert result.external_api_call_performed is False
    assert result.live_order_executed is False
    assert result.real_adapter_call_performed is False
    assert result.telegram_real_send is False
    assert result.production_cutover_executable is False
    assert result.live_mode_enable_allowed is False


def test_step208_validation_artifacts_exist():
    root = Path(__file__).resolve().parents[1]
    execute_paper_trading_candidate_registry(root, write_output=True)
    validation = validate_paper_trading_candidate_registry(root)
    assert validation.status == STEP208_VALIDATION_OK
    assert validation.result_hash_valid is True
    assert validation.source_step207_present is True
    assert validation.registry_json_exists is True
    assert validation.registry_csv_exists is True
    assert validation.registry_markdown_exists is True
    assert validation.no_paper_trade_execution is True
    assert validation.no_auto_promotion is True
