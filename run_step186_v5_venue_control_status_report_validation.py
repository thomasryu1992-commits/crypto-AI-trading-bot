from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from crypto_ai_system.operator_commands.venue_control import VenueControlStore
from crypto_ai_system.ops.v5_daily_operation_with_report import run_v5_daily_operation_with_report
from crypto_ai_system.web.read_only_panel_api import WebReadOnlyPanelAPI


def main() -> None:
    root = Path(".step186_validation_runtime")
    if root.exists():
        shutil.rmtree(root)
    root.mkdir(parents=True, exist_ok=True)
    VenueControlStore(root).disable("standx", "step186_validation", "validator")
    result = run_v5_daily_operation_with_report(data_dir=root / "data", storage_dir=root / "storage", mode="shadow", write_output=True)
    web = WebReadOnlyPanelAPI(root).handle_request("/api/venue-control").to_dict()
    summary = result.get("summary") or {}
    validation = {
        "status": "STEP186_VENUE_CONTROL_STATUS_REPORT_OK" if result.get("status") == "STEP180_V5_DAILY_REPORT_TELEGRAM_OK" and summary.get("venue_control_status") == "VENUE_CONTROL_OK" and "standx" in (summary.get("disabled_venues") or []) and web.get("status") == "OK" else "STEP186_VENUE_CONTROL_STATUS_REPORT_NOT_READY",
        "daily_operation_status": result.get("daily_operation_status"),
        "venue_control_status": summary.get("venue_control_status"),
        "disabled_venues": summary.get("disabled_venues"),
        "web_panel_status": web.get("status"),
        "telegram_real_send": result.get("telegram_real_send"),
        "live_order_executed": result.get("live_order_executed"),
        "files": result.get("files"),
    }
    Path("STEP186_V5_BUILD_VALIDATION.json").write_text(json.dumps(validation, indent=2, sort_keys=True), encoding="utf-8")
    print(validation["status"])
    print("venue_control_status:", validation["venue_control_status"])
    print("disabled_venues:", validation["disabled_venues"])
    print("web_panel_status:", validation["web_panel_status"])
    print("live_order_executed:", validation["live_order_executed"])


if __name__ == "__main__":
    main()
