from scripts.common import bootstrap
ROOT = bootstrap()

import json
import os

from scheduler.daily_operation_flow import run_daily_operation_flow
from scheduler.production_readiness import run_production_readiness_check


if __name__ == "__main__":
    operation = run_daily_operation_flow(
        project_root=ROOT,
        telegram_mode=os.getenv("TELEGRAM_DELIVERY_MODE", "dry_run"),
    )
    readiness = run_production_readiness_check(storage_dir=ROOT / "storage", operation_result=operation)
    print("STEP166_DAILY_OPERATION_PRODUCTION_CHECK_OK" if readiness.get("status") in {"READY", "WARN"} else "STEP166_DAILY_OPERATION_PRODUCTION_CHECK_FAILED")
    print("operation_status:", operation.get("status"))
    print("production_readiness:", readiness.get("status"))
    print("recovery_plan:", readiness.get("recovery_plan", {}).get("status"))
