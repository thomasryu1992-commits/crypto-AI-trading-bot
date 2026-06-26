from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from .incident_runbook import IncidentRunbook
from .kill_switch import KillSwitchStore


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class RecoveryAction:
    name: str
    command: str
    reason: str
    safe_to_auto_run: bool = False
    operator_required: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class RecoveryManager:
    """Builds recovery plans and local resume flags without live mutations."""

    def __init__(self, root: str | Path = ".") -> None:
        self.root = Path(root)
        self.latest = self.root / "storage" / "latest"
        self.plan_path = self.latest / "recovery_plan_latest.json"
        self.resume_path = self.latest / "resume_status_latest.json"
        self.audit_path = self.root / "data" / "events" / "recovery_command_audit.jsonl"
        self.runbook = IncidentRunbook(self.root)
        self.kill_store = KillSwitchStore(self.root)

    def build_plan(self, reason: str = "operator_requested") -> Dict[str, Any]:
        incident = self.runbook.diagnose()
        actions: List[RecoveryAction] = []
        for finding in incident.get("findings", []):
            name = finding.get("name")
            if name == "production_readiness_not_ready":
                actions.append(RecoveryAction("rerun_production_readiness", "python run_step178_v5_production_operation_validation.py", finding.get("detail", "readiness not ready")))
            elif name == "daily_operation_not_ok":
                actions.append(RecoveryAction("rerun_daily_operation", "python run_step179_v5_daily_operation.py", finding.get("detail", "daily operation not ok")))
            elif name == "dead_letter_events_present":
                actions.append(RecoveryAction("inspect_dead_letter_queue", "inspect data/events/dead_letter.jsonl then replay StoreWriterWorker", finding.get("detail", "dead letters present")))
            elif name == "kill_switch_active":
                actions.append(RecoveryAction("manual_resume_after_checks", "/resume CONFIRM_EMERGENCY_COMMAND", finding.get("detail", "kill switch active"), safe_to_auto_run=False))
            elif name == "venue_disabled":
                actions.append(RecoveryAction("verify_and_enable_venue", "/enable-venue CONFIRM_EMERGENCY_COMMAND <venue>", finding.get("detail", "venue disabled"), safe_to_auto_run=False))
            elif name == "all_venues_disabled_by_operator":
                actions.append(RecoveryAction("all_venues_disabled_recovery", "/incident then /enable-venue CONFIRM_EMERGENCY_COMMAND <venue>", finding.get("detail", "all venues disabled"), safe_to_auto_run=False))
            elif name == "venue_disabled_duration_watch":
                actions.append(RecoveryAction("venue_disabled_duration_review", "/recover then verify disabled venues", finding.get("detail", "venue disabled duration watch"), safe_to_auto_run=False))
            elif name == "selected_venue_disabled_by_operator":
                actions.append(RecoveryAction("selected_venue_disabled_reroute_or_enable", "verify backup route or /enable-venue CONFIRM_EMERGENCY_COMMAND <venue>", finding.get("detail", "selected venue disabled"), safe_to_auto_run=False))
            else:
                actions.append(RecoveryAction(f"review_{name}", finding.get("recommended_action", "manual review"), finding.get("detail", "manual review required")))
        if not actions:
            actions.append(RecoveryAction("no_action_required", "none", "No incident findings detected.", safe_to_auto_run=False, operator_required=False))
        payload = {
            "status": "RECOVERY_PLAN_CREATED",
            "reason": reason,
            "incident_status": incident.get("status"),
            "action_count": len(actions),
            "actions": [a.to_dict() for a in actions],
            "safety": {
                "plan_only": True,
                "auto_execute_actions": False,
                "live_order_executed": False,
                "real_adapter_call_performed": False,
                "telegram_real_send": False,
            },
            "timestamp": utc_now_iso(),
        }
        self.plan_path.parent.mkdir(parents=True, exist_ok=True)
        self.plan_path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
        self._audit({"event_type": "recovery.plan_created", "reason": reason, "action_count": len(actions)})
        return payload

    def resume(self, operator_id: str = "unknown", reason: str = "operator_requested") -> Dict[str, Any]:
        # Local recovery only: clear local kill switch after explicit command.
        kill_before = self.kill_store.read()
        payload = {
            "kill_switch_active": False,
            "reason": reason,
            "operator_id": operator_id,
            "previous_kill_switch_active": bool(kill_before.get("kill_switch_active")),
            "updated_at": utc_now_iso(),
        }
        self.kill_store.path.parent.mkdir(parents=True, exist_ok=True)
        self.kill_store.path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
        result = {
            "status": "LOCAL_RESUME_FLAG_SET",
            "message": "Local kill switch cleared. Live adapters remain disabled until separate cutover approval.",
            "resume": payload,
            "safety": {
                "live_order_executed": False,
                "real_adapter_call_performed": False,
                "live_adapters_enabled": False,
                "telegram_real_send": False,
            },
            "timestamp": utc_now_iso(),
        }
        self.resume_path.parent.mkdir(parents=True, exist_ok=True)
        self.resume_path.write_text(json.dumps(result, indent=2, sort_keys=True), encoding="utf-8")
        self._audit({"event_type": "recovery.resume_local_flag_set", "operator_id": operator_id, "reason": reason})
        return result

    def _audit(self, event: Dict[str, Any]) -> None:
        self.audit_path.parent.mkdir(parents=True, exist_ok=True)
        record = {"timestamp": utc_now_iso(), **event, "live_order_executed": False, "real_adapter_call_performed": False}
        with self.audit_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, sort_keys=True) + "\n")
