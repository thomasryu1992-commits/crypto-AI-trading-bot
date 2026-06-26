from pathlib import Path

from crypto_ai_system.backtest.walk_forward_validation import (
    STEP205_STATUS_OK,
    STEP205_VALIDATION_OK,
    execute_walk_forward_validation,
    validate_walk_forward_validation,
)


def main() -> int:
    root = Path(__file__).resolve().parent
    result = execute_walk_forward_validation(root, write_output=True)
    validation = validate_walk_forward_validation(root)
    if result.status != STEP205_STATUS_OK or validation.status != STEP205_VALIDATION_OK:
        print("STEP205_V5_WALK_FORWARD_VALIDATION_FAILED")
        print(validation.to_dict())
        return 1
    print("STEP205_V5_WALK_FORWARD_VALIDATION_OK")
    print(f"evaluated_candidate_count: {result.evaluated_candidate_count}")
    print(f"review_candidate_count: {result.review_candidate_count}")
    print(f"watchlist_candidate_count: {result.watchlist_candidate_count}")
    print(f"blocked_candidate_count: {result.blocked_candidate_count}")
    print(f"walk_forward_execution_performed: {result.walk_forward_execution_performed}")
    print(f"auto_strategy_promotion: {result.auto_strategy_promotion}")
    print(f"external_api_call_performed: {result.external_api_call_performed}")
    print(f"live_order_executed: {result.live_order_executed}")
    print(f"telegram_real_send: {result.telegram_real_send}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
