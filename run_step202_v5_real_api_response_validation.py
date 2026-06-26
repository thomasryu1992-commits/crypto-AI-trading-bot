from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from crypto_ai_system.data.real_api_response_validator import (  # noqa: E402
    STEP202_API_VALIDATION_OK,
    STEP202_API_VALIDATION_RESULT_OK,
    build_real_api_response_validation_suite,
    validate_real_api_response_validation_result,
)


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True), encoding="utf-8")


def main() -> None:
    suite = build_real_api_response_validation_suite(ROOT, write_output=True)
    validation = validate_real_api_response_validation_result(suite.json_path)
    ok = (
        suite.status == STEP202_API_VALIDATION_OK
        and validation.status == STEP202_API_VALIDATION_RESULT_OK
        and suite.price_data_present is True
        and suite.external_api_call_performed is False
        and suite.live_order_executed is False
        and suite.real_adapter_call_performed is False
        and suite.telegram_real_send is False
        and suite.live_cutover_allowed is False
    )
    payload = {
        "status": "STEP202_V5_REAL_API_RESPONSE_VALIDATION_OK" if ok else "STEP202_V5_REAL_API_RESPONSE_VALIDATION_FAILED",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "suite": suite.to_dict(),
        "validation": validation.to_dict(),
        "source_count": suite.source_count,
        "pass_count": suite.pass_count,
        "warn_count": suite.warn_count,
        "fail_count": suite.fail_count,
        "optional_missing_count": suite.optional_missing_count,
        "hard_required_failure_count": suite.hard_required_failure_count,
        "live_cutover_blocker_count": suite.live_cutover_blocker_count,
        "price_data_present": suite.price_data_present,
        "price_data_timeframes": suite.price_data_timeframes,
        "external_api_call_performed": suite.external_api_call_performed,
        "live_order_executed": suite.live_order_executed,
        "real_adapter_call_performed": suite.real_adapter_call_performed,
        "telegram_real_send": suite.telegram_real_send,
        "live_cutover_allowed": suite.live_cutover_allowed,
    }
    write_json(ROOT / "STEP202_V5_BUILD_VALIDATION.json", payload)
    write_json(ROOT / "data/reports/step202_v5_real_api_response_validation_result.json", payload)

    report = ROOT / "STEP202_V5_REAL_API_RESPONSE_VALIDATION_REPORT.md"
    existing = report.read_text(encoding="utf-8") if report.exists() else ""
    summary = (
        "\n## Build Validation\n"
        f"- Status: `{payload['status']}`\n"
        f"- Source count: {suite.source_count}\n"
        f"- Pass / warn / fail: {suite.pass_count} / {suite.warn_count} / {suite.fail_count}\n"
        f"- Optional missing neutral: {suite.optional_missing_count}\n"
        f"- Hard-required failure count: {suite.hard_required_failure_count}\n"
        f"- Live-cutover blocker count: {suite.live_cutover_blocker_count}\n"
        f"- Price data present: {suite.price_data_present}\n"
        f"- External API call performed: {suite.external_api_call_performed}\n"
        f"- Live order executed: {suite.live_order_executed}\n"
    )
    report.write_text(existing + summary, encoding="utf-8")

    if not ok:
        raise SystemExit(json.dumps(payload, indent=2, ensure_ascii=False))

    print("STEP202_V5_REAL_API_RESPONSE_VALIDATION_OK")
    print(f"source_count: {suite.source_count}")
    print(f"pass_count: {suite.pass_count}")
    print(f"warn_count: {suite.warn_count}")
    print(f"fail_count: {suite.fail_count}")
    print(f"optional_missing_count: {suite.optional_missing_count}")
    print(f"hard_required_failure_count: {suite.hard_required_failure_count}")
    print(f"live_cutover_blocker_count: {suite.live_cutover_blocker_count}")
    print(f"price_data_present: {suite.price_data_present}")
    print(f"price_data_timeframes: {suite.price_data_timeframes}")
    print(f"external_api_call_performed: {suite.external_api_call_performed}")
    print(f"live_order_executed: {suite.live_order_executed}")
    print(f"telegram_real_send: {suite.telegram_real_send}")


if __name__ == "__main__":
    main()
