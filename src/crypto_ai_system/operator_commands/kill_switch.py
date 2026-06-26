from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict


class KillSwitchStore:
    def __init__(self, root: str | Path = ".") -> None:
        self.root = Path(root)
        self.path = self.root / "storage" / "latest" / "kill_switch_status.json"
        self.audit_path = self.root / "data" / "events" / "operator_command_audit.jsonl"

    def read(self) -> Dict[str, Any]:
        if not self.path.exists():
            return {
                "kill_switch_active": False,
                "reason": "not_set",
                "updated_at": None,
            }
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except Exception:
            return {
                "kill_switch_active": True,
                "reason": "corrupt_kill_switch_file_fail_closed",
                "updated_at": None,
            }

    def activate(self, reason: str, operator_id: str = "unknown") -> Dict[str, Any]:
        payload = {
            "kill_switch_active": True,
            "reason": reason or "operator_requested",
            "operator_id": operator_id,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
        self.append_audit({"event_type": "operator.kill_switch_activated", **payload})
        return payload

    def append_audit(self, event: Dict[str, Any]) -> None:
        self.audit_path.parent.mkdir(parents=True, exist_ok=True)
        record = {"timestamp": datetime.now(timezone.utc).isoformat(), **event}
        with self.audit_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, sort_keys=True) + "\n")
