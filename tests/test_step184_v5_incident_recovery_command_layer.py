from __future__ import annotations

import json
from pathlib import Path

from src.crypto_ai_system.notify.telegram_command_router import TelegramCommandMessage, TelegramCommandRouter
from src.crypto_ai_system.operator_commands import OperatorCommandHandler, OperatorCommandRequest
from src.crypto_ai_system.operator_commands.incident_runbook import IncidentRunbook
from src.crypto_ai_system.operator_commands.recovery_manager import RecoveryManager
from src.crypto_ai_system.operator_commands.venue_control import VenueControlStore
from src.crypto_ai_system.web.read_only_panel_api import WebReadOnlyPanelAPI


def _write_policy(root: Path) -> None:
    p = root / "config" / "operator_allowlist.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({
        "operators": {
            "admin": {"role": "admin"},
            "viewer": {"role": "viewer"},
            "risk": {"role": "risk_manager"},
        },
        "allow_unknown_read_only": False,
        "require_confirmation_for": ["/kill", "/reduce", "/close", "/recover", "/resume", "/disable-venue", "/enable-venue"],
        "emergency_confirmation_phrase": "CONFIRM_EMERGENCY_COMMAND",
        "fail_closed": True,
    }), encoding="utf-8")


def test_incident_runbook_is_read_only_and_writes_latest(tmp_path: Path):
    runbook = IncidentRunbook(tmp_path)
    payload = runbook.diagnose()
    assert payload["safety"]["read_only_diagnosis"] is True
    assert payload["safety"]["live_order_executed"] is False
    assert (tmp_path / "storage" / "latest" / "incident_runbook_latest.json").exists()


def test_recovery_plan_is_plan_only_and_no_auto_execution(tmp_path: Path):
    manager = RecoveryManager(tmp_path)
    plan = manager.build_plan("unit_test")
    assert plan["status"] == "RECOVERY_PLAN_CREATED"
    assert plan["safety"]["plan_only"] is True
    assert plan["safety"]["auto_execute_actions"] is False
    assert plan["safety"]["live_order_executed"] is False


def test_venue_control_disable_enable_local_flags_only(tmp_path: Path):
    store = VenueControlStore(tmp_path)
    disabled = store.disable("standx", "unit_test", "risk")
    assert "standx" in disabled["disabled_venues"]
    assert store.is_disabled("standx") is True
    enabled = store.enable("standx", "unit_test", "risk")
    assert "standx" not in enabled["disabled_venues"]
    assert store.is_disabled("standx") is False
    assert (tmp_path / "data" / "events" / "venue_control_audit.jsonl").exists()


def test_operator_access_control_for_recovery_commands(tmp_path: Path):
    _write_policy(tmp_path)
    handler = OperatorCommandHandler(tmp_path)
    incident = handler.handle(OperatorCommandRequest(command="/incident", operator_id="viewer"))
    assert incident.status == "OK"
    denied = handler.handle(OperatorCommandRequest(command="/recover", operator_id="viewer", write_allowed=True, confirmation_phrase="CONFIRM_EMERGENCY_COMMAND"))
    assert denied.status == "ACCESS_DENIED"
    missing_phrase = handler.handle(OperatorCommandRequest(command="/recover", operator_id="admin", write_allowed=True))
    assert missing_phrase.status == "ACCESS_DENIED"
    approved = handler.handle(OperatorCommandRequest(command="/recover", operator_id="admin", write_allowed=True, confirmation_phrase="CONFIRM_EMERGENCY_COMMAND"))
    assert approved.status == "RECOVERY_PLAN_CREATED"
    assert approved.safety["live_order_executed"] is False


def test_operator_venue_commands_require_authorization_and_write_local_state(tmp_path: Path):
    _write_policy(tmp_path)
    handler = OperatorCommandHandler(tmp_path)
    dry = handler.handle(OperatorCommandRequest(command="/disable-venue", operator_id="risk", confirmation_phrase="CONFIRM_EMERGENCY_COMMAND", args={"venue": "standx"}))
    assert dry.status == "VENUE_CONTROL_DRY_RUN_ONLY"
    written = handler.handle(OperatorCommandRequest(command="/disable-venue", operator_id="risk", write_allowed=True, confirmation_phrase="CONFIRM_EMERGENCY_COMMAND", args={"venue": "standx"}))
    assert written.status == "VENUE_DISABLED_LOCAL"
    assert "standx" in written.data["disabled_venues"]
    enabled = handler.handle(OperatorCommandRequest(command="/enable-venue", operator_id="risk", write_allowed=True, confirmation_phrase="CONFIRM_EMERGENCY_COMMAND", args={"venue": "standx"}))
    assert enabled.status == "VENUE_ENABLED_LOCAL"
    assert "standx" not in enabled.data["disabled_venues"]


def test_resume_clears_local_kill_switch_without_live_adapter(tmp_path: Path):
    _write_policy(tmp_path)
    handler = OperatorCommandHandler(tmp_path)
    kill = handler.handle(OperatorCommandRequest(command="/kill", operator_id="admin", write_allowed=True, confirmation_phrase="CONFIRM_EMERGENCY_COMMAND", args={"reason": "unit_test"}))
    assert kill.status == "KILL_SWITCH_ACTIVATED"
    resume = handler.handle(OperatorCommandRequest(command="/resume", operator_id="admin", write_allowed=True, confirmation_phrase="CONFIRM_EMERGENCY_COMMAND", args={"reason": "unit_test"}))
    assert resume.status == "LOCAL_RESUME_FLAG_SET"
    assert resume.data["safety"]["live_adapters_enabled"] is False
    status = json.loads((tmp_path / "storage" / "latest" / "kill_switch_status.json").read_text())
    assert status["kill_switch_active"] is False


def test_telegram_router_and_web_panel_support_incident_recovery_routes(tmp_path: Path):
    _write_policy(tmp_path)
    router = TelegramCommandRouter(tmp_path)
    incident = router.route(TelegramCommandMessage(text="/incident", operator_id="viewer"))
    assert incident.command == "/incident"
    assert incident.sent is False
    disable = router.route(TelegramCommandMessage(text="/disable-venue CONFIRM_EMERGENCY_COMMAND standx", operator_id="risk", write_allowed=True))
    assert disable.command_result["status"] == "VENUE_DISABLED_LOCAL"
    assert disable.safety["live_order_executed"] is False
    web = WebReadOnlyPanelAPI(tmp_path)
    response = web.handle_request("/api/incident", method="GET")
    assert response.status == "OK"
    assert response.safety["read_only"] is True
    post = web.handle_request("/api/incident", method="POST")
    assert post.status == "METHOD_NOT_ALLOWED_READ_ONLY_PANEL"
