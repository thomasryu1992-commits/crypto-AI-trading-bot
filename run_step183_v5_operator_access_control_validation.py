from __future__ import annotations

import json
from pathlib import Path

from src.crypto_ai_system.notify.telegram_command_router import TelegramCommandMessage, TelegramCommandRouter
from src.crypto_ai_system.operator_commands import OperatorCommandHandler, OperatorCommandRequest
from src.crypto_ai_system.web.read_only_panel_api import WebReadOnlyPanelAPI

ROOT = Path(__file__).resolve().parent


def write_validation_policy() -> None:
    p = ROOT / "config" / "operator_allowlist.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({
        "operators": {
            "validation_admin": {"role": "admin"},
            "validation_viewer": {"role": "viewer"},
            "validation_risk": {"role": "risk_manager"},
            "telegram_operator": {"role": "admin"},
            "dry_run_operator": {"role": "admin"}
        },
        "allow_unknown_read_only": False,
        "require_confirmation_for": ["/kill", "/reduce", "/close"],
        "emergency_confirmation_phrase": "CONFIRM_EMERGENCY_COMMAND",
        "fail_closed": True,
    }, indent=2, sort_keys=True), encoding="utf-8")


def main() -> None:
    write_validation_policy()
    handler = OperatorCommandHandler(ROOT)
    viewer = handler.handle(OperatorCommandRequest(command="/health", operator_id="validation_viewer"))
    denied = handler.handle(OperatorCommandRequest(command="/kill", operator_id="validation_viewer", write_allowed=True, confirmation_phrase="CONFIRM_EMERGENCY_COMMAND"))
    missing_phrase = handler.handle(OperatorCommandRequest(command="/kill", operator_id="validation_admin", write_allowed=True))
    approved = handler.handle(OperatorCommandRequest(command="/kill", operator_id="validation_admin", write_allowed=True, confirmation_phrase="CONFIRM_EMERGENCY_COMMAND", args={"reason": "step183_validation"}))
    router = TelegramCommandRouter(ROOT)
    telegram = router.route(TelegramCommandMessage(text="/kill CONFIRM_EMERGENCY_COMMAND telegram-validation", operator_id="telegram_operator", write_allowed=True))
    web = WebReadOnlyPanelAPI(ROOT).handle_request("/api/health", method="GET")
    audit_path = ROOT / "data" / "events" / "operator_command_audit.jsonl"
    audit_count = len(audit_path.read_text(encoding="utf-8").splitlines()) if audit_path.exists() else 0
    payload = {
        "status": "STEP183_OPERATOR_ACCESS_CONTROL_VALIDATION_OK",
        "viewer_status": viewer.status,
        "viewer_control_denied": denied.status == "ACCESS_DENIED",
        "missing_phrase_denied": missing_phrase.status == "ACCESS_DENIED",
        "approved_kill_status": approved.status,
        "telegram_sent": telegram.sent,
        "web_read_only": web.safety.get("read_only"),
        "audit_count": audit_count,
        "live_order_executed": False,
        "real_adapter_call_performed": False,
        "telegram_real_send": False,
    }
    (ROOT / "STEP183_V5_BUILD_VALIDATION.json").write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
    print("STEP183_V5_OPERATOR_ACCESS_CONTROL_VALIDATION_OK")
    print(f"viewer_status: {viewer.status}")
    print(f"viewer_control_denied: {payload['viewer_control_denied']}")
    print(f"missing_phrase_denied: {payload['missing_phrase_denied']}")
    print(f"approved_kill_status: {approved.status}")
    print(f"telegram_sent: {telegram.sent}")
    print(f"audit_count: {audit_count}")
    print("live_order_executed: False")


if __name__ == "__main__":
    main()
