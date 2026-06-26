from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

from crypto_ai_system.operator_commands.incident_runbook import IncidentRunbook
from crypto_ai_system.operator_commands.recovery_manager import RecoveryManager
from crypto_ai_system.operator_commands.venue_control import VenueControlStore
from crypto_ai_system.ops.v5_daily_operation_with_report import run_v5_daily_operation_with_report
from crypto_ai_system.ops.v5_venue_control_incident_automation import build_v5_venue_control_incident_status
from crypto_ai_system.web.read_only_panel_api import WebReadOnlyPanelAPI


def test_step187_disabled_venue_duration_escalates_and_links_recovery(tmp_path: Path) -> None:
    store = VenueControlStore(tmp_path)
    payload = store.disable("standx", "unit_test", "operator")
    old_time = (datetime.now(timezone.utc) - timedelta(hours=4)).isoformat()
    payload["updated_at"] = old_time
    store.path.write_text(__import__("json").dumps(payload), encoding="utf-8")

    result = build_v5_venue_control_incident_status(root=tmp_path, disabled_threshold_minutes=120, write_output=True)
    assert result["status"] == "VENUE_CONTROL_INCIDENT_DEGRADED"
    assert result["severity"] == "high"
    assert result["recovery_required"] is True
    assert result["recovery_plan_linked"] is True
    assert result["safety"]["auto_recovery_execute"] is False
    assert result["safety"]["live_order_executed"] is False
    assert (tmp_path / "storage" / "latest" / "v5_venue_control_incident_status.json").exists()
    assert (tmp_path / "storage" / "latest" / "v5_venue_control_recovery_linkage.json").exists()


def test_step187_all_venues_disabled_is_critical(tmp_path: Path) -> None:
    store = VenueControlStore(tmp_path)
    for venue in ["extended", "hyperliquid", "standx"]:
        store.disable(venue, "unit_test", "operator")
    result = build_v5_venue_control_incident_status(root=tmp_path, write_output=True)
    assert result["status"] == "VENUE_CONTROL_INCIDENT_CRITICAL"
    assert result["severity"] == "critical"
    assert result["recovery_required"] is True
    names = {item["name"] for item in result["incidents"]}
    assert "all_venues_disabled_by_operator" in names
    assert result["safety"]["real_adapter_call_performed"] is False


def test_step187_incident_runbook_and_recovery_plan_include_venue_control_findings(tmp_path: Path) -> None:
    store = VenueControlStore(tmp_path)
    for venue in ["extended", "hyperliquid", "standx"]:
        store.disable(venue, "unit_test", "operator")
    incident = IncidentRunbook(tmp_path).diagnose()
    names = {finding["name"] for finding in incident["findings"]}
    assert "all_venues_disabled_by_operator" in names
    plan = RecoveryManager(tmp_path).build_plan("unit_test")
    commands = "\n".join(action["command"] for action in plan["actions"])
    assert "/enable-venue CONFIRM_EMERGENCY_COMMAND" in commands
    assert plan["safety"]["auto_execute_actions"] is False
    assert plan["safety"]["live_order_executed"] is False


def test_step187_daily_report_telegram_and_web_panel_include_incident_status(tmp_path: Path) -> None:
    VenueControlStore(tmp_path).disable("standx", "unit_test", "operator")
    result = run_v5_daily_operation_with_report(data_dir=tmp_path / "data", storage_dir=tmp_path / "storage", mode="shadow", write_output=True)
    summary = result["summary"]
    assert summary["venue_control_incident_status"] in {"VENUE_CONTROL_INCIDENT_MONITORING", "VENUE_CONTROL_INCIDENT_DEGRADED"}
    assert summary["venue_control_recovery_plan_linked"] is True
    report_text = Path(result["files"]["report"]).read_text(encoding="utf-8")
    assert "Venue Control Incident Automation" in report_text
    telegram_text = Path(result["files"]["telegram_dry_run"]).read_text(encoding="utf-8")
    assert "Incident:" in telegram_text
    api = WebReadOnlyPanelAPI(tmp_path)
    response = api.handle_request("/api/venue-control-incident").to_dict()
    assert response["status"] == "OK"
    assert response["data"]["venue_control_incident"]["venue_control_incident"]["recovery_plan_linked"] is True
    assert response["safety"]["live_order_executed"] is False
