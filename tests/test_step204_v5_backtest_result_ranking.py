from pathlib import Path

from crypto_ai_system.backtest.backtest_result_ranking import (
    execute_backtest_result_ranking,
    validate_backtest_result_ranking,
)


def test_step204_ranking_generates_24_ranked_candidates():
    root = Path(__file__).resolve().parents[1]
    result = execute_backtest_result_ranking(root, write_output=True)
    assert result.status == "STEP204_V5_BACKTEST_RESULT_RANKING_OK"
    assert result.ranked_candidate_count == 24
    assert result.top_candidate_count == 10
    assert result.ranking_execution_performed is True


def test_step204_ranking_has_promotion_status_and_blockers():
    root = Path(__file__).resolve().parents[1]
    result = execute_backtest_result_ranking(root, write_output=True)
    statuses = {item["promotion_status"] for item in result.top_candidates}
    assert statuses
    assert result.promotion_candidate_count + result.watchlist_candidate_count + result.blocked_candidate_count == 24
    assert isinstance(result.blocker_summary, dict)
    assert len(result.blocker_summary) >= 1


def test_step204_ranking_preserves_no_live_side_effects():
    root = Path(__file__).resolve().parents[1]
    result = execute_backtest_result_ranking(root, write_output=True)
    assert result.external_api_call_performed is False
    assert result.live_order_executed is False
    assert result.real_adapter_call_performed is False
    assert result.telegram_real_send is False
    assert result.production_cutover_executable is False
    assert result.live_mode_enable_allowed is False


def test_step204_validation_passes_after_execution():
    root = Path(__file__).resolve().parents[1]
    execute_backtest_result_ranking(root, write_output=True)
    validation = validate_backtest_result_ranking(root)
    assert validation.status == "STEP204_V5_BACKTEST_RESULT_RANKING_VALIDATION_OK"
    assert validation.blocking_failure_count == 0
    assert validation.result_hash_valid is True
    assert validation.has_24_ranked_candidates is True
    assert validation.no_live_side_effects is True
