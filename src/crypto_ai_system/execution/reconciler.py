from __future__ import annotations

from config.settings import ORDER_RESULT_PATH, PAPER_STATE_PATH, RECONCILIATION_PATH
from core.json_io import atomic_write_json, read_json
from core.time_utils import utc_now_iso
from core.event_log import log_event


RECONCILER_MODE = "CHECK_ONLY"
LIVE_POSITION_SYNC_ENABLED_BY_THIS_MODULE = False
EXTERNAL_EXECUTION_SYNC_PERFORMED = False


def run_reconciler() -> dict:
    order = read_json(ORDER_RESULT_PATH, {})
    paper = read_json(PAPER_STATE_PATH, {})
    result = {
        "created_at": utc_now_iso(),
        "status": "RECONCILED",
        "order_status": order.get("status"),
        "paper_active": bool(paper.get("active_position")),
        "notes": [],
        "reconciler_mode": RECONCILER_MODE,
        "live_position_sync_enabled_by_this_module": LIVE_POSITION_SYNC_ENABLED_BY_THIS_MODULE,
        "external_execution_sync_performed": EXTERNAL_EXECUTION_SYNC_PERFORMED,
    }
    if order.get("status") == "SHADOW_ONLY" and not paper.get("active_position"):
        result["notes"].append("shadow_order_exists_without_active_paper_position")
    atomic_write_json(RECONCILIATION_PATH, result)
    log_event("reconciliation_completed", {"status": result["status"], "notes": result["notes"]})
    return result


def reconcile_execution_state() -> dict:
    """Compatibility wrapper: live execution is intentionally disabled in Step158."""
    result = {
        "created_at": utc_now_iso(),
        "status": "NO_LIVE_EXECUTION",
        "mode": "SAFE_COMPATIBILITY_RECONCILE",
        "notes": ["live execution remains blocked; use shadow/order logs only"],
        "reconciler_mode": RECONCILER_MODE,
        "live_position_sync_enabled_by_this_module": LIVE_POSITION_SYNC_ENABLED_BY_THIS_MODULE,
        "external_execution_sync_performed": EXTERNAL_EXECUTION_SYNC_PERFORMED,
    }
    atomic_write_json(RECONCILIATION_PATH, result)
    log_event("reconciliation_completed", {"status": result["status"]})
    return result


def main() -> None:
    result = run_reconciler()
    print(f"Reconciler: {result['status']}")


if __name__ == "__main__":
    main()
