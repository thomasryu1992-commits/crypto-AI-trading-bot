from scripts.common import bootstrap
ROOT = bootstrap()

import os
from scheduler.production_cutover import build_production_cutover_checklist


if __name__ == "__main__":
    checklist = build_production_cutover_checklist(
        storage_dir=ROOT / "storage",
        target=os.getenv("PRODUCTION_CUTOVER_TARGET", "telegram_send"),
    )
    print("STEP167_PRODUCTION_CUTOVER_CHECK_OK" if checklist.get("ready") else "STEP167_PRODUCTION_CUTOVER_CHECK_NOT_READY")
    print("target:", checklist.get("target"))
    print("status:", checklist.get("status"))
    print("required_failures:", len(checklist.get("required_failures", [])))
