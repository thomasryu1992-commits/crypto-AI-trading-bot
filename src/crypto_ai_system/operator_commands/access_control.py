from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, Set

READ_PERMISSIONS = {"read:health", "read:position", "read:orders", "read:feedback", "read:incident"}
CONTROL_PERMISSIONS = {"control:kill", "control:reduce", "control:close", "control:recover", "control:resume", "control:venue"}
EMERGENCY_COMMANDS = {"/kill", "/reduce", "/close", "/recover", "/resume", "/disable-venue", "/enable-venue"}

COMMAND_PERMISSION_MAP = {
    "/health": "read:health",
    "/status": "read:health",
    "/position": "read:position",
    "/orders": "read:orders",
    "/feedback": "read:feedback",
    "/incident": "read:incident",
    "/kill": "control:kill",
    "/reduce": "control:reduce",
    "/close": "control:close",
    "/recover": "control:recover",
    "/resume": "control:resume",
    "/disable-venue": "control:venue",
    "/enable-venue": "control:venue",
}

ROLE_PERMISSIONS = {
    "viewer": READ_PERMISSIONS,
    "operator": READ_PERMISSIONS | {"control:kill", "control:recover"},
    "risk_manager": READ_PERMISSIONS | CONTROL_PERMISSIONS,
    "admin": READ_PERMISSIONS | CONTROL_PERMISSIONS,
}


@dataclass
class AccessDecision:
    allowed: bool
    operator_id: str
    role: str
    command: str
    permission: str | None
    status: str
    reason: str
    confirmation_required: bool = False
    confirmation_passed: bool = False
    policy_source: str = "default_compatibility_policy"
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class OperatorAccessControl:
    """Allowlist and role-based command access control for operator commands.

    The default policy preserves existing local validation behavior while still
    producing an auditable access decision. Strict production behavior can be
    enabled by adding data/config/operator_allowlist.json.
    """

    def __init__(self, root: str | Path = ".", policy_path: str | Path | None = None) -> None:
        self.root = Path(root)
        self.policy_path = Path(policy_path) if policy_path else self.root / "config" / "operator_allowlist.json"
        self.policy = self._load_policy()

    def _load_policy(self) -> Dict[str, Any]:
        if self.policy_path.exists():
            try:
                data = json.loads(self.policy_path.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    data.setdefault("policy_source", str(self.policy_path))
                    return data
            except Exception:
                return {
                    "policy_source": "corrupt_policy_fail_closed",
                    "operators": {},
                    "fail_closed": True,
                    "policy_load_error": True,
                }
        return {
            "policy_source": "default_compatibility_policy",
            "operators": {
                "dry_run_operator": {"role": "admin"},
                "telegram_operator": {"role": "admin"},
                "local_validation": {"role": "admin"},
            },
            "allow_unknown_read_only": True,
            "unknown_read_only_role": "viewer",
            "require_confirmation_for": [],
            "emergency_confirmation_phrase": "CONFIRM_EMERGENCY_COMMAND",
            "fail_closed": False,
        }

    def evaluate(self, *, operator_id: str, command: str, confirmation_phrase: str | None = None) -> AccessDecision:
        cmd = (command or "").strip().lower()
        if not cmd.startswith("/"):
            cmd = f"/{cmd}"
        permission = COMMAND_PERMISSION_MAP.get(cmd)
        policy_source = str(self.policy.get("policy_source", "unknown"))
        if not permission:
            return AccessDecision(False, operator_id, "none", cmd, None, "ACCESS_DENIED", "unsupported_command", policy_source=policy_source)
        if self.policy.get("policy_load_error"):
            return AccessDecision(False, operator_id, "none", cmd, permission, "ACCESS_DENIED", "operator_policy_load_error", policy_source=policy_source)

        operators = self.policy.get("operators") or {}
        operator_record = operators.get(operator_id)
        role = None
        if isinstance(operator_record, dict):
            role = str(operator_record.get("role", "viewer"))
        elif isinstance(operator_record, str):
            role = operator_record
        elif permission.startswith("read:") and self.policy.get("allow_unknown_read_only", False):
            role = str(self.policy.get("unknown_read_only_role", "viewer"))
        else:
            return AccessDecision(False, operator_id, "none", cmd, permission, "ACCESS_DENIED", "operator_not_allowlisted", policy_source=policy_source)

        permissions: Set[str] = set(ROLE_PERMISSIONS.get(role, set()))
        extra_permissions = set((operator_record or {}).get("permissions", [])) if isinstance(operator_record, dict) else set()
        permissions |= extra_permissions
        if permission not in permissions:
            return AccessDecision(False, operator_id, role, cmd, permission, "ACCESS_DENIED", "permission_not_granted", policy_source=policy_source)

        require_for = set(self.policy.get("require_confirmation_for") or [])
        confirmation_required = cmd in require_for or (self.policy.get("require_confirmation_for_emergency", False) and cmd in EMERGENCY_COMMANDS)
        expected = str(self.policy.get("emergency_confirmation_phrase", "CONFIRM_EMERGENCY_COMMAND"))
        confirmation_passed = (not confirmation_required) or (confirmation_phrase == expected)
        if not confirmation_passed:
            return AccessDecision(
                False,
                operator_id,
                role,
                cmd,
                permission,
                "ACCESS_DENIED",
                "emergency_confirmation_required",
                confirmation_required=True,
                confirmation_passed=False,
                policy_source=policy_source,
            )
        return AccessDecision(
            True,
            operator_id,
            role,
            cmd,
            permission,
            "ACCESS_GRANTED",
            "permission_granted",
            confirmation_required=confirmation_required,
            confirmation_passed=confirmation_passed,
            policy_source=policy_source,
        )

    def write_example_policy(self) -> Path:
        example = {
            "operators": {
                "alice_admin": {"role": "admin"},
                "bob_viewer": {"role": "viewer"},
                "risk_operator": {"role": "risk_manager"},
            },
            "allow_unknown_read_only": False,
            "require_confirmation_for": ["/kill", "/reduce", "/close"],
            "emergency_confirmation_phrase": "CONFIRM_EMERGENCY_COMMAND",
            "fail_closed": True,
        }
        self.policy_path.parent.mkdir(parents=True, exist_ok=True)
        self.policy_path.write_text(json.dumps(example, indent=2, sort_keys=True), encoding="utf-8")
        return self.policy_path
