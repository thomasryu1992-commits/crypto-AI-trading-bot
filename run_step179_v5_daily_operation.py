from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))
sys.path.insert(0, str(PROJECT_ROOT))

from crypto_ai_system.ops.v5_daily_operation import run_v5_daily_operation


def main() -> int:
    result = run_v5_daily_operation(data_dir="data", storage_dir="storage", mode="shadow", write_output=True)
    Path("STEP179_V5_BUILD_VALIDATION.json").write_text(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
    print(result["status"])
    print("hot_path_status:", result["hot_path_status"])
    print("cold_path_status:", result["cold_path_status"])
    print("worker_written_events:", result["worker_written_events"])
    print("feedback_status:", result["feedback_status"])
    print("readiness_status:", result["readiness_status"])
    print("cutover_status:", result["cutover_status"])
    print("live_order_executed:", result["live_order_executed"])
    return 0 if result["status"] == "STEP179_V5_DAILY_OPERATION_OK" else 1


if __name__ == "__main__":
    raise SystemExit(main())
