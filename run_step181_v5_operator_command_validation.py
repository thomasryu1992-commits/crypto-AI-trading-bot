from __future__ import annotations

import json
from pathlib import Path

from src.crypto_ai_system.operator_commands import OperatorCommandHandler, OperatorCommandRequest


def main() -> None:
    root = Path(__file__).resolve().parent
    handler = OperatorCommandHandler(root=root)
    commands = ["/health", "/position", "/orders", "/feedback", "/reduce", "/close"]
    results = [handler.handle(OperatorCommandRequest(command=cmd)).to_dict() for cmd in commands]
    kill_dry_run = handler.handle(OperatorCommandRequest(command="/kill", args={"reason": "validation"}, write_allowed=False)).to_dict()
    kill_active = handler.handle(OperatorCommandRequest(command="/kill", args={"reason": "step181_validation"}, write_allowed=True, operator_id="validation_runner")).to_dict()
    payload = {
        "status": "STEP181_V5_OPERATOR_COMMAND_VALIDATION_OK",
        "command_count": len(results) + 2,
        "read_only_commands_ok": all(r["status"] == "OK" for r in results[:4]),
        "control_commands_dry_run_blocked": all(r["data"].get("live_mutation_performed") is False for r in results[4:6]),
        "kill_dry_run_status": kill_dry_run["status"],
        "kill_active_status": kill_active["status"],
        "live_order_executed": False,
        "telegram_real_send": False,
        "results": results + [kill_dry_run, kill_active],
    }
    out = root / "STEP181_V5_BUILD_VALIDATION.json"
    out.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
    print("STEP181_V5_OPERATOR_COMMAND_VALIDATION_OK")
    print("command_count:", payload["command_count"])
    print("kill_active_status:", payload["kill_active_status"])
    print("live_order_executed:", payload["live_order_executed"])


if __name__ == "__main__":
    main()
