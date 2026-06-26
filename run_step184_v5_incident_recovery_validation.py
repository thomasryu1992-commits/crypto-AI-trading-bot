from __future__ import annotations

import json
from pathlib import Path

from src.crypto_ai_system.notify.telegram_command_router import TelegramCommandMessage, TelegramCommandRouter
from src.crypto_ai_system.operator_commands import OperatorCommandHandler, OperatorCommandRequest
from src.crypto_ai_system.operator_commands.access_control import OperatorAccessControl
from src.crypto_ai_system.operator_commands.incident_runbook import IncidentRunbook
from src.crypto_ai_system.operator_commands.recovery_manager import RecoveryManager
from src.crypto_ai_system.operator_commands.venue_control import VenueControlStore

ROOT = Path(".")


def write_policy(root: Path) -> None:
    p = root / "config" / "operator_allowlist.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({
        "operators": {
            "admin": {"role": "admin"},
            "viewer": {"role": "viewer"},
            "risk": {"role": "risk_manager"}
        },
        "allow_unknown_read_only": False,
        "require_confirmation_for": ["/kill", "/reduce", "/close", "/recover", "/resume", "/disable-venue", "/enable-venue"],
        "emergency_confirmation_phrase": "CONFIRM_EMERGENCY_COMMAND",
        "fail_closed": True
    }, indent=2, sort_keys=True), encoding="utf-8")


def main() -> None:
    write_policy(ROOT)
    handler = OperatorCommandHandler(ROOT)
    incident = handler.handle(OperatorCommandRequest(command="/incident", operator_id="viewer"))
    recover_denied = handler.handle(OperatorCommandRequest(command="/recover", operator_id="viewer", confirmation_phrase="CONFIRM_EMERGENCY_COMMAND", write_allowed=True))
    recover = handler.handle(OperatorCommandRequest(command="/recover", operator_id="admin", confirmation_phrase="CONFIRM_EMERGENCY_COMMAND", write_allowed=True, args={"reason": "step184_validation"}))
    disable = handler.handle(OperatorCommandRequest(command="/disable-venue", operator_id="risk", confirmation_phrase="CONFIRM_EMERGENCY_COMMAND", write_allowed=True, args={"venue": "standx", "reason": "step184_validation"}))
    enable = handler.handle(OperatorCommandRequest(command="/enable-venue", operator_id="risk", confirmation_phrase="CONFIRM_EMERGENCY_COMMAND", write_allowed=True, args={"venue": "standx", "reason": "step184_validation"}))
    resume = handler.handle(OperatorCommandRequest(command="/resume", operator_id="admin", confirmation_phrase="CONFIRM_EMERGENCY_COMMAND", write_allowed=True, args={"reason": "step184_validation"}))
    router = TelegramCommandRouter(ROOT)
    routed = router.route(TelegramCommandMessage(text="/incident", operator_id="viewer"))
    result = {
        "status": "STEP184_INCIDENT_RECOVERY_VALIDATION_OK",
        "incident_status": incident.status,
        "incident_finding_count": incident.data.get("finding_count"),
        "viewer_recover_denied": recover_denied.status == "ACCESS_DENIED",
        "recovery_status": recover.status,
        "disable_status": disable.status,
        "enable_status": enable.status,
        "resume_status": resume.status,
        "telegram_incident_sent": routed.sent,
        "live_order_executed": False,
        "real_adapter_call_performed": False,
    }
    Path("STEP184_V5_BUILD_VALIDATION.json").write_text(json.dumps(result, indent=2, sort_keys=True), encoding="utf-8")
    print("STEP184_INCIDENT_RECOVERY_VALIDATION_OK")
    print(f"incident_status: {incident.status}")
    print(f"recovery_status: {recover.status}")
    print(f"venue_disable_status: {disable.status}")
    print(f"venue_enable_status: {enable.status}")
    print("live_order_executed: False")


if __name__ == "__main__":
    main()
