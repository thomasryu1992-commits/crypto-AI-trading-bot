from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))
sys.path.insert(0, str(PROJECT_ROOT))

from crypto_ai_system.ops.v5_daily_operation_with_report import run_v5_daily_operation_with_report


def main() -> int:
    result = run_v5_daily_operation_with_report(data_dir="data", storage_dir="storage", mode="shadow", write_output=True)
    Path("STEP180_V5_BUILD_VALIDATION.json").write_text(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True, default=str), encoding="utf-8")
    print(result["status"])
    print("daily_operation_status:", result["daily_operation_status"])
    print("telegram_status:", result["telegram_status"])
    print("report_contains_required_sections:", result["report_contains_required_sections"])
    print("live_order_executed:", result["live_order_executed"])
    print("telegram_real_send:", result["telegram_real_send"])
    return 0 if result["status"] == "STEP180_V5_DAILY_REPORT_TELEGRAM_OK" else 1


if __name__ == "__main__":
    raise SystemExit(main())
