from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict


class OperatorCommandAuditLogger:
    """Append-only audit log for every operator command attempt."""

    def __init__(self, root: str | Path = ".") -> None:
        self.root = Path(root)
        self.audit_path = self.root / "data" / "events" / "operator_command_audit.jsonl"
        self.latest_path = self.root / "storage" / "latest" / "operator_command_audit_latest.json"

    def append(self, record: Dict[str, Any]) -> Dict[str, Any]:
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event_type": "operator.command_attempt",
            **record,
        }
        self.audit_path.parent.mkdir(parents=True, exist_ok=True)
        with self.audit_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(payload, sort_keys=True) + "\n")
        self.latest_path.parent.mkdir(parents=True, exist_ok=True)
        self.latest_path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
        return payload
