from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Any, Dict, List


READ_ONLY_COMMANDS = {"/health", "/position", "/orders", "/feedback", "/status", "/incident"}
CONTROL_COMMANDS = {"/kill", "/reduce", "/close", "/recover", "/resume", "/disable-venue", "/enable-venue"}
SUPPORTED_COMMANDS = READ_ONLY_COMMANDS | CONTROL_COMMANDS


@dataclass
class OperatorCommandRequest:
    command: str
    args: Dict[str, Any] = field(default_factory=dict)
    source: str = "local_validation"
    operator_id: str = "dry_run_operator"
    dry_run: bool = True
    write_allowed: bool = False
    confirmation_phrase: str | None = None
    request_id: str | None = None

    def normalized_command(self) -> str:
        cmd = (self.command or "").strip().lower()
        if not cmd.startswith("/"):
            cmd = f"/{cmd}"
        return cmd


@dataclass
class OperatorCommandResult:
    command: str
    status: str
    message: str
    data: Dict[str, Any] = field(default_factory=dict)
    safety: Dict[str, Any] = field(default_factory=dict)
    audit_event: Dict[str, Any] = field(default_factory=dict)
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
