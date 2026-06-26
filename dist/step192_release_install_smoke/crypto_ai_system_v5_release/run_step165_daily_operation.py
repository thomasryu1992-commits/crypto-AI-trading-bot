from scripts.common import bootstrap
ROOT = bootstrap()

import json
import os

from scheduler.daily_operation_flow import run_daily_operation_flow


if __name__ == "__main__":
    result = run_daily_operation_flow(
        project_root=ROOT,
        telegram_mode=os.getenv("TELEGRAM_DELIVERY_MODE", "dry_run"),
    )
    print("STEP165_DAILY_OPERATION_FLOW_OK" if result.get("status") == "OK" else "STEP165_DAILY_OPERATION_FLOW_FAILED")
    print("status:", result.get("status"))
    print("scheduler_health:", result.get("scheduler_health", {}).get("status"))
    print("steps:", ", ".join(f"{s.get('name')}={s.get('ok')}" for s in result.get("steps", [])))
