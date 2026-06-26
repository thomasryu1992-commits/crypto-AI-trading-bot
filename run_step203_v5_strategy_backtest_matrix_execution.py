from pathlib import Path

from crypto_ai_system.backtest.strategy_matrix_execution import (
    execute_strategy_backtest_matrix,
    validate_strategy_backtest_matrix,
)


def main() -> int:
    root = Path(__file__).resolve().parent
    result = execute_strategy_backtest_matrix(root, write_output=True)
    validation = validate_strategy_backtest_matrix(root)
    if validation.blocking_failure_count:
        print("STEP203_V5_STRATEGY_BACKTEST_MATRIX_EXECUTION_FAILED")
        print(f"blocking_failures: {validation.blocking_failures}")
        return 1
    print("STEP203_V5_STRATEGY_BACKTEST_MATRIX_EXECUTION_OK")
    print(f"experiment_count: {result.experiment_count}")
    print(f"comparison_group_count: {result.comparison_group_count}")
    print(f"executed_backtest_count: {result.executed_backtest_count}")
    print(f"valid_comparison_count: {result.valid_comparison_count}")
    print(f"top_candidate_count: {len(result.top_candidates)}")
    print(f"backtest_execution_performed: {result.backtest_execution_performed}")
    print(f"external_api_call_performed: {result.external_api_call_performed}")
    print(f"live_order_executed: {result.live_order_executed}")
    print(f"telegram_real_send: {result.telegram_real_send}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
