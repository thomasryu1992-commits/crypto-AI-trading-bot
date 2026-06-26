from __future__ import annotations

import json
import shutil
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from crypto_ai_system.operator_commands.recovery_manager import RecoveryManager
from crypto_ai_system.operator_commands.venue_control import VenueControlStore
from crypto_ai_system.ops.v5_daily_operation_with_report import run_v5_daily_operation_with_report
from crypto_ai_system.ops.v5_venue_control_incident_automation import build_v5_venue_control_incident_status
from crypto_ai_system.web.read_only_panel_api import WebReadOnlyPanelAPI


def main() -> None:
    root = Path(".step187_validation_runtime")
    if root.exists():
        shutil.rmtree(root)
    root.mkdir(parents=True, exist_ok=True)

    store = VenueControlStore(root)
    payload = store.disable("standx", "step187_validation", "validator")
    payload["updated_at"] = (datetime.now(timezone.utc) - timedelta(hours=4)).isoformat()
    store.path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")

    incident = build_v5_venue_control_incident_status(root=root, disabled_threshold_minutes=120, write_output=True)
    recovery = RecoveryManager(root).build_plan("step187_validation")
    daily = run_v5_daily_operation_with_report(data_dir=root / "data", storage_dir=root / "storage", mode="shadow", write_output=True)
    web = WebReadOnlyPanelAPI(root).handle_request("/api/venue-control-incident").to_dict()

    validation = {
        "status": "STEP187_VENUE_CONTROL_INCIDENT_AUTOMATION_OK" if incident.get("status") == "VENUE_CONTROL_INCIDENT_DEGRADED" and recovery.get("status") == "RECOVERY_PLAN_CREATED" and daily.get("status") == "STEP180_V5_DAILY_REPORT_TELEGRAM_OK" and web.get("status") == "OK" else "STEP187_VENUE_CONTROL_INCIDENT_AUTOMATION_NOT_READY",
        "incident_status": incident.get("status"),
        "severity": incident.get("severity"),
        "recovery_required": incident.get("recovery_required"),
        "recovery_plan_status": recovery.get("status"),
        "daily_report_status": daily.get("status"),
        "web_panel_status": web.get("status"),
        "live_order_executed": False,
        "real_adapter_call_performed": False,
        "files": {
            "incident": str(root / "storage" / "latest" / "v5_venue_control_incident_status.json"),
            "recovery_linkage": str(root / "storage" / "latest" / "v5_venue_control_recovery_linkage.json"),
            "recovery_plan": str(root / "storage" / "latest" / "recovery_plan_latest.json"),
        },
    }
    Path("STEP187_V5_BUILD_VALIDATION.json").write_text(json.dumps(validation, indent=2, sort_keys=True), encoding="utf-8")
    print(validation["status"])
    print("incident_status:", validation["incident_status"])
    print("severity:", validation["severity"])
    print("recovery_required:", validation["recovery_required"])
    print("web_panel_status:", validation["web_panel_status"])
    print("live_order_executed:", validation["live_order_executed"])


if __name__ == "__main__":
    main()
