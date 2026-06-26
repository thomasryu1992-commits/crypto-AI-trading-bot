from __future__ import annotations

from pathlib import Path

from crypto_ai_system.notify.v5_telegram_summary import build_v5_telegram_daily_summary
from crypto_ai_system.operator_commands.read_only_panel import OperatorReadOnlyPanel
from crypto_ai_system.operator_commands.venue_control import VenueControlStore
from crypto_ai_system.ops.v5_daily_operation_with_report import run_v5_daily_operation_with_report
from crypto_ai_system.ops.v5_venue_control_status import build_v5_venue_control_status
from crypto_ai_system.web.read_only_panel_api import WebReadOnlyPanelAPI


def test_step186_builds_venue_control_status_snapshot(tmp_path: Path) -> None:
    VenueControlStore(tmp_path).disable("standx", "unit_test", "risk")
    status = build_v5_venue_control_status(root=tmp_path, selected_venue="hyperliquid", write_output=True)
    assert status["status"] == "VENUE_CONTROL_OK"
    assert status["disabled_venues"] == ["standx"]
    assert "hyperliquid" in status["enabled_venues"]
    assert status["selected_venue_disabled"] is False
    assert status["local_control_only"] is True
    assert status["live_order_executed"] is False
    assert (tmp_path / "storage" / "latest" / "v5_venue_control_status_report.json").exists()


def test_step186_daily_report_and_telegram_include_venue_control(tmp_path: Path) -> None:
    VenueControlStore(tmp_path).disable("standx", "unit_test", "risk")
    result = run_v5_daily_operation_with_report(data_dir=tmp_path / "data", storage_dir=tmp_path / "storage", mode="shadow", write_output=True)
    assert result["status"] == "STEP180_V5_DAILY_REPORT_TELEGRAM_OK"
    summary = result["summary"]
    assert summary["venue_control_status"] == "VENUE_CONTROL_OK"
    assert summary["disabled_venues"] == ["standx"]
    report_text = Path(result["files"]["report"]).read_text(encoding="utf-8")
    assert "Venue Control" in report_text
    assert "Disabled Venues: standx" in report_text
    telegram_text = Path(result["files"]["telegram_dry_run"]).read_text(encoding="utf-8")
    assert "Venue Control" in telegram_text
    assert "standx" in telegram_text


def test_step186_telegram_summary_renders_venue_control_section() -> None:
    msg = build_v5_telegram_daily_summary({
        "status": "STEP179_V5_DAILY_OPERATION_OK",
        "safety_status": "SAFE_DRY_RUN",
        "hot_path_status": "HOT_PATH_COMPLETED",
        "parallel_gate_status": "PARALLEL_GATES_PASSED",
        "parallel_gate_count": 5,
        "selected_venue": "extended",
        "venue_control_status": "VENUE_CONTROL_OK",
        "disabled_venues": ["hyperliquid"],
        "selected_venue_disabled": False,
        "shadow_status": "SHADOW_RECONCILED",
        "shadow_lifecycle_state": "RECONCILED",
        "cold_path_status": "CONSUMED",
        "worker_written_events": 7,
        "feedback_status": "FEEDBACK_EVALUATED",
        "candidate_count": 1,
        "promotion_decision": "approved_live",
        "readiness_status": "READY",
        "cutover_status": "READY_FOR_V5_CUTOVER",
        "live_order_executed": False,
        "auto_live_apply": False,
        "telegram_real_send": False,
    })
    assert "[Venue Control]" in msg
    assert "Disabled: hyperliquid" in msg


def test_step186_web_panel_exposes_venue_control_read_only(tmp_path: Path) -> None:
    VenueControlStore(tmp_path).disable("hyperliquid", "unit_test", "risk")
    panel = OperatorReadOnlyPanel(tmp_path)
    venue_control = panel.venue_control()
    assert venue_control["status"] == "VENUE_CONTROL_OK"
    assert venue_control["disabled_venues"] == ["hyperliquid"]
    assert venue_control["real_adapter_call_performed"] is False

    api = WebReadOnlyPanelAPI(tmp_path)
    response = api.handle_request("/api/venue-control", method="GET").to_dict()
    assert response["status"] == "OK"
    assert response["data"]["venue_control"]["disabled_venues"] == ["hyperliquid"]
    assert response["safety"]["read_only"] is True
    assert response["safety"]["live_order_executed"] is False

    dashboard = api.dashboard_payload()
    assert dashboard["venue_control"]["disabled_venues"] == ["hyperliquid"]
