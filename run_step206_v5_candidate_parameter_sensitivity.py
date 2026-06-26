from pathlib import Path

from crypto_ai_system.backtest.candidate_parameter_sensitivity import (
    STEP206_STATUS_OK,
    STEP206_VALIDATION_OK,
    execute_candidate_parameter_sensitivity,
    validate_candidate_parameter_sensitivity,
)


def main() -> int:
    root = Path(__file__).resolve().parent
    result = execute_candidate_parameter_sensitivity(root, write_output=True)
    validation = validate_candidate_parameter_sensitivity(root)
    if result.status != STEP206_STATUS_OK or validation.status != STEP206_VALIDATION_OK:
        print("STEP206_V5_CANDIDATE_PARAMETER_SENSITIVITY_FAILED")
        print(validation.to_dict())
        return 1
    print("STEP206_V5_CANDIDATE_PARAMETER_SENSITIVITY_OK")
    print(f"evaluated_candidate_count: {result.evaluated_candidate_count}")
    print(f"sensitivity_variant_count: {result.sensitivity_variant_count}")
    print(f"robust_candidate_count: {result.robust_candidate_count}")
    print(f"watchlist_candidate_count: {result.watchlist_candidate_count}")
    print(f"blocked_candidate_count: {result.blocked_candidate_count}")
    print(f"parameter_sensitivity_execution_performed: {result.parameter_sensitivity_execution_performed}")
    print(f"auto_strategy_promotion: {result.auto_strategy_promotion}")
    print(f"external_api_call_performed: {result.external_api_call_performed}")
    print(f"live_order_executed: {result.live_order_executed}")
    print(f"telegram_real_send: {result.telegram_real_send}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
