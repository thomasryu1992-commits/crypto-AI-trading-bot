from pathlib import Path

from crypto_ai_system.backtest.backtest_result_ranking import (
    execute_backtest_result_ranking,
    validate_backtest_result_ranking,
)


def main() -> int:
    root = Path(__file__).resolve().parent
    result = execute_backtest_result_ranking(root, write_output=True)
    validation = validate_backtest_result_ranking(root)
    if validation.blocking_failure_count:
        print("STEP204_V5_BACKTEST_RESULT_RANKING_FAILED")
        print(f"blocking_failures: {validation.blocking_failures}")
        return 1
    print("STEP204_V5_BACKTEST_RESULT_RANKING_OK")
    print(f"ranked_candidate_count: {result.ranked_candidate_count}")
    print(f"promotion_candidate_count: {result.promotion_candidate_count}")
    print(f"watchlist_candidate_count: {result.watchlist_candidate_count}")
    print(f"blocked_candidate_count: {result.blocked_candidate_count}")
    print(f"top_candidate_count: {result.top_candidate_count}")
    print(f"ranking_execution_performed: {result.ranking_execution_performed}")
    print(f"external_api_call_performed: {result.external_api_call_performed}")
    print(f"live_order_executed: {result.live_order_executed}")
    print(f"telegram_real_send: {result.telegram_real_send}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
