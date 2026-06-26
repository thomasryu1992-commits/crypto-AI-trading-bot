from __future__ import annotations

import traceback

from config.settings import LATEST_DIR
from core.json_io import atomic_write_json
from core.time_utils import utc_now_iso


def _safe_permission_fix() -> None:
    try:
        from fix_storage_permissions import main as fix_storage_permissions
        fix_storage_permissions()
    except Exception:
        pass


def run_operational_dry_run() -> dict:
    _safe_permission_fix()
    try:
        from run_full_cycle import run_full_cycle
        result = run_full_cycle()
        out = {
            "created_at": utc_now_iso(),
            "status": "PASSED",
            "mode": "operational_dry_run_step150_stable",
            "final_decision": result.get("trade_decision", {}).get("final_decision"),
            "data_health": result.get("data_health", {}).get("status"),
            "order_status": result.get("order", {}).get("status"),
            "spreadsheet_status": result.get("spreadsheet", {}).get("status"),
        }
        atomic_write_json(LATEST_DIR / "operational_dry_run_result.json", out)
        print("Operational dry run Step150: PASSED")
        return out
    except Exception as exc:
        out = {
            "created_at": utc_now_iso(),
            "status": "FAILED",
            "mode": "operational_dry_run_step150_stable",
            "error_type": exc.__class__.__name__,
            "error": str(exc),
            "traceback_tail": traceback.format_exc().splitlines()[-12:],
        }
        atomic_write_json(LATEST_DIR / "operational_dry_run_result.json", out)
        print("Operational dry run Step150: FAILED")
        print(f"{exc.__class__.__name__}: {exc}")
        print("Detail saved to storage/latest/operational_dry_run_result.json")
        return out


def main() -> None:
    run_operational_dry_run()


if __name__ == "__main__":
    main()
