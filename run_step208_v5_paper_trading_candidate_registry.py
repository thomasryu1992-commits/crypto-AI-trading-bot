from pathlib import Path

from crypto_ai_system.backtest.paper_trading_candidate_registry import (
    STEP208_STATUS_OK,
    STEP208_VALIDATION_OK,
    execute_paper_trading_candidate_registry,
    validate_paper_trading_candidate_registry,
)


def main() -> int:
    root = Path(__file__).resolve().parent
    result = execute_paper_trading_candidate_registry(root, write_output=True)
    validation = validate_paper_trading_candidate_registry(root)
    if result.status != STEP208_STATUS_OK or validation.status != STEP208_VALIDATION_OK:
        print("STEP208_V5_PAPER_TRADING_CANDIDATE_REGISTRY_FAILED")
        print(validation.to_dict())
        return 1
    print("STEP208_V5_PAPER_TRADING_CANDIDATE_REGISTRY_OK")
    print(f"candidate_count: {result.candidate_count}")
    print(f"registry_review_count: {result.registry_review_count}")
    print(f"registry_watchlist_count: {result.registry_watchlist_count}")
    print(f"registry_blocked_count: {result.registry_blocked_count}")
    print(f"paper_candidate_registry_created: {result.paper_candidate_registry_created}")
    print(f"paper_tracking_enabled: {result.paper_tracking_enabled}")
    print(f"paper_trade_execution_enabled: {result.paper_trade_execution_enabled}")
    print(f"auto_strategy_promotion: {result.auto_strategy_promotion}")
    print(f"external_api_call_performed: {result.external_api_call_performed}")
    print(f"live_order_executed: {result.live_order_executed}")
    print(f"telegram_real_send: {result.telegram_real_send}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
