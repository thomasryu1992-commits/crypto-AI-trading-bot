from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


@dataclass
class IncidentFinding:
    name: str
    severity: str
    status: str
    detail: str
    recommended_action: str
    data: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class IncidentRunbook:
    """Builds a read-only incident diagnosis from local v5 operation artifacts.

    Step184 intentionally keeps this as a local, audit-ready runbook layer. It
    does not execute recovery actions, does not call live adapters, and does not
    send Telegram messages. Control commands can reference the findings and then
    write local intent flags only after access-control approval.
    """

    def __init__(self, root: str | Path = ".") -> None:
        self.root = Path(root)
        self.latest = self.root / "storage" / "latest"
        self.events = self.root / "data" / "events"
        self.output_path = self.latest / "incident_runbook_latest.json"

    def diagnose(self) -> Dict[str, Any]:
        findings: List[IncidentFinding] = []
        readiness = _read_json(self.latest / "v5_production_readiness_result.json", {})
        cutover = _read_json(self.latest / "v5_production_cutover_checklist.json", {})
        daily = _read_json(self.latest / "v5_daily_operation_summary.json", {})
        telegram = _read_json(self.latest / "telegram_command_route_latest.json", {})
        kill = _read_json(self.latest / "kill_switch_status.json", {"kill_switch_active": False})
        venue_control = _read_json(self.latest / "venue_control_status.json", {"disabled_venues": []})
        dead_letter_path = self.events / "dead_letter.jsonl"
        event_path = self.events / "hot_path_events.jsonl"

        readiness_status = readiness.get("status") or readiness.get("readiness_status") or "UNKNOWN"
        if readiness_status not in {"READY", "OK"}:
            findings.append(IncidentFinding(
                name="production_readiness_not_ready",
                severity="high",
                status="OPEN",
                detail=f"v5 production readiness is {readiness_status}.",
                recommended_action="run_step178_v5_production_operation_validation.py",
                data={"readiness_status": readiness_status},
            ))

        cutover_status = cutover.get("status") or cutover.get("cutover_status") or "UNKNOWN"
        if cutover_status not in {"READY_FOR_V5_CUTOVER", "READY", "OK"}:
            findings.append(IncidentFinding(
                name="cutover_not_ready",
                severity="medium",
                status="OPEN",
                detail=f"v5 cutover checklist is {cutover_status}.",
                recommended_action="run_step178_v5_production_operation_validation.py",
                data={"cutover_status": cutover_status},
            ))

        daily_status = daily.get("status") or daily.get("daily_operation_status") or "UNKNOWN"
        if daily_status not in {"STEP179_V5_DAILY_OPERATION_OK", "OK"}:
            findings.append(IncidentFinding(
                name="daily_operation_not_ok",
                severity="medium",
                status="OPEN",
                detail=f"v5 daily operation status is {daily_status}.",
                recommended_action="run_step179_v5_daily_operation.py",
                data={"daily_operation_status": daily_status},
            ))

        if kill.get("kill_switch_active"):
            findings.append(IncidentFinding(
                name="kill_switch_active",
                severity="critical",
                status="OPEN",
                detail="Local kill switch is active. Resume requires explicit operator command and confirmation.",
                recommended_action="/resume CONFIRM_EMERGENCY_COMMAND after recovery checks pass",
                data=kill,
            ))

        disabled_venues = venue_control.get("disabled_venues") or []
        if disabled_venues:
            findings.append(IncidentFinding(
                name="venue_disabled",
                severity="medium",
                status="OPEN",
                detail="One or more venues are locally disabled.",
                recommended_action="/enable-venue CONFIRM_EMERGENCY_COMMAND <venue> after venue health is verified",
                data={"disabled_venues": disabled_venues},
            ))

        # Step187: elevate venue-control state into incident severity and recovery linkage.
        try:
            from crypto_ai_system.ops.v5_venue_control_incident_automation import build_v5_venue_control_incident_status

            venue_incident = build_v5_venue_control_incident_status(root=self.root, write_output=True)
            for incident in venue_incident.get("incidents", []):
                findings.append(IncidentFinding(
                    name=str(incident.get("name") or "venue_control_incident"),
                    severity=str(incident.get("severity") or "medium"),
                    status=str(incident.get("status") or "OPEN"),
                    detail=str(incident.get("detail") or "Venue control incident detected."),
                    recommended_action=str(incident.get("recommended_action") or "/recover"),
                    data=dict(incident.get("data") or {}),
                ))
        except Exception as exc:
            findings.append(IncidentFinding(
                name="venue_control_incident_automation_failed",
                severity="high",
                status="OPEN",
                detail=f"Venue control incident automation failed: {exc}",
                recommended_action="run_step187_v5_venue_control_incident_validation.py",
                data={},
            ))

        dead_letter_count = 0
        if dead_letter_path.exists():
            try:
                dead_letter_count = len([line for line in dead_letter_path.read_text(encoding="utf-8").splitlines() if line.strip()])
            except Exception:
                dead_letter_count = -1
        if dead_letter_count:
            findings.append(IncidentFinding(
                name="dead_letter_events_present",
                severity="high" if dead_letter_count == -1 or dead_letter_count > 0 else "low",
                status="OPEN",
                detail=f"Dead letter queue has {dead_letter_count} event(s).",
                recommended_action="run StoreWriterWorker replay and inspect data/events/dead_letter.jsonl",
                data={"dead_letter_count": dead_letter_count},
            ))

        event_count = 0
        if event_path.exists():
            try:
                event_count = len([line for line in event_path.read_text(encoding="utf-8").splitlines() if line.strip()])
            except Exception:
                event_count = -1
        if event_count == 0:
            findings.append(IncidentFinding(
                name="no_hot_path_events",
                severity="low",
                status="OPEN",
                detail="No Hot Path events found. This may be normal before first run.",
                recommended_action="run_step179_v5_daily_operation.py",
                data={"event_count": event_count},
            ))

        severity_order = {"critical": 4, "high": 3, "medium": 2, "low": 1}
        max_sev = max((severity_order.get(f.severity, 0) for f in findings), default=0)
        incident_status = "NO_INCIDENT" if not findings else ("CRITICAL" if max_sev >= 4 else "DEGRADED")
        payload = {
            "status": incident_status,
            "finding_count": len(findings),
            "findings": [f.to_dict() for f in findings],
            "recommended_recovery_actions": [f.recommended_action for f in findings],
            "latest_artifacts": {
                "readiness_status": readiness_status,
                "cutover_status": cutover_status,
                "daily_operation_status": daily_status,
                "last_telegram_command_status": telegram.get("status"),
                "kill_switch_active": bool(kill.get("kill_switch_active")),
                "disabled_venues": disabled_venues,
                "dead_letter_count": dead_letter_count,
                "hot_path_event_count": event_count,
            },
            "safety": {
                "read_only_diagnosis": True,
                "live_order_executed": False,
                "real_adapter_call_performed": False,
                "telegram_real_send": False,
            },
            "timestamp": utc_now_iso(),
        }
        self.output_path.parent.mkdir(parents=True, exist_ok=True)
        self.output_path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
        return payload
