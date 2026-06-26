from __future__ import annotations

import json
from pathlib import Path

from src.crypto_ai_system.notify.telegram_command_router import TelegramCommandMessage, TelegramCommandRouter
from src.crypto_ai_system.operator_commands import OperatorCommandHandler, OperatorCommandRequest
from src.crypto_ai_system.operator_commands.access_control import OperatorAccessControl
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
        "require_confirmation_for": ["/kill", "/reduce", "/close"],
        "emergency_confirmation_phrase": "CONFIRM_EMERGENCY_COMMAND",
        "fail_closed": True,
    }), encoding="utf-8")


def test_access_control_denies_unknown_and_viewer_control(tmp_path: Path):
    _write_policy(tmp_path)
    handler = OperatorCommandHandler(root=tmp_path)
    unknown = handler.handle(OperatorCommandRequest(command="/health", operator_id="unknown"))
    assert unknown.status == "ACCESS_DENIED"
    viewer_health = handler.handle(OperatorCommandRequest(command="/health", operator_id="viewer"))
    assert viewer_health.status == "OK"
    viewer_kill = handler.handle(OperatorCommandRequest(command="/kill", operator_id="viewer", write_allowed=True, confirmation_phrase="CONFIRM_EMERGENCY_COMMAND"))
    assert viewer_kill.status == "ACCESS_DENIED"


def test_emergency_confirmation_phrase_required_for_control(tmp_path: Path):
    _write_policy(tmp_path)
    handler = OperatorCommandHandler(root=tmp_path)
    no_phrase = handler.handle(OperatorCommandRequest(command="/kill", operator_id="admin", write_allowed=True))
    assert no_phrase.status == "ACCESS_DENIED"
    assert no_phrase.data["access_decision"]["reason"] == "emergency_confirmation_required"
    with_phrase = handler.handle(OperatorCommandRequest(command="/kill", operator_id="admin", write_allowed=True, confirmation_phrase="CONFIRM_EMERGENCY_COMMAND", args={"reason": "step183"}))
    assert with_phrase.status == "KILL_SWITCH_ACTIVATED"
    assert with_phrase.safety["live_order_executed"] is False


def test_operator_command_audit_log_written_for_allow_and_deny(tmp_path: Path):
    _write_policy(tmp_path)
    handler = OperatorCommandHandler(root=tmp_path)
    handler.handle(OperatorCommandRequest(command="/health", operator_id="viewer"))
    handler.handle(OperatorCommandRequest(command="/close", operator_id="viewer"))
    audit_path = tmp_path / "data" / "events" / "operator_command_audit.jsonl"
    rows = [json.loads(line) for line in audit_path.read_text().splitlines()]
    assert len(rows) >= 2
    statuses = {row["status"] for row in rows}
    assert "OK" in statuses
    assert "ACCESS_DENIED" in statuses
    assert all(row["live_order_executed"] is False for row in rows)


def test_telegram_router_passes_confirmation_and_never_sends(tmp_path: Path):
    _write_policy(tmp_path)
    router = TelegramCommandRouter(root=tmp_path)
    denied = router.route(TelegramCommandMessage(text="/kill validation", operator_id="admin", write_allowed=True))
    assert denied.command_result["status"] == "ACCESS_DENIED"
    allowed = router.route(TelegramCommandMessage(text="/kill CONFIRM_EMERGENCY_COMMAND validation", operator_id="admin", write_allowed=True))
    assert allowed.command_result["status"] == "KILL_SWITCH_ACTIVATED"
    assert allowed.sent is False
    assert allowed.safety["telegram_real_send"] is False
    assert allowed.safety["live_order_executed"] is False


def test_web_panel_remains_read_only_under_access_layer(tmp_path: Path):
    _write_policy(tmp_path)
    api = WebReadOnlyPanelAPI(root=tmp_path)
    response = api.handle_request("/api/health", method="GET")
    # Web panel uses dry_run_operator/default compatibility only when no strict allowlist.
    # With strict allowlist it can be blocked safely, but must not mutate anything.
    assert response.safety["read_only"] is True
    assert response.safety["live_order_executed"] is False
    post = api.handle_request("/api/health", method="POST")
    assert post.status == "METHOD_NOT_ALLOWED_READ_ONLY_PANEL"
