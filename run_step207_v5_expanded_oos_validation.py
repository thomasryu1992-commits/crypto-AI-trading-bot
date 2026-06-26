from pathlib import Path

from crypto_ai_system.backtest.expanded_oos_validation import (
    STEP207_STATUS_OK,
    STEP207_VALIDATION_OK,
    execute_expanded_oos_validation,
    validate_expanded_oos_validation,
)


def main() -> int:
    root = Path(__file__).resolve().parent
    result = execute_expanded_oos_validation(root, write_output=True)
    validation = validate_expanded_oos_validation(root)
    if result.status != STEP207_STATUS_OK or validation.status != STEP207_VALIDATION_OK:
        print("STEP207_V5_EXPANDED_OOS_VALIDATION_FAILED")
        print(validation.to_dict())
        return 1
    print("STEP207_V5_EXPANDED_OOS_VALIDATION_OK")
    print(f"evaluated_candidate_count: {result.evaluated_candidate_count}")
    print(f"oos_window_result_count: {result.oos_window_result_count}")
    print(f"regime_result_count: {result.regime_result_count}")
    print(f"expanded_review_candidate_count: {result.expanded_review_candidate_count}")
    print(f"expanded_watchlist_candidate_count: {result.expanded_watchlist_candidate_count}")
    print(f"expanded_blocked_candidate_count: {result.expanded_blocked_candidate_count}")
    print(f"expanded_oos_execution_performed: {result.expanded_oos_execution_performed}")
    print(f"auto_strategy_promotion: {result.auto_strategy_promotion}")
    print(f"external_api_call_performed: {result.external_api_call_performed}")
    print(f"live_order_executed: {result.live_order_executed}")
    print(f"telegram_real_send: {result.telegram_real_send}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
