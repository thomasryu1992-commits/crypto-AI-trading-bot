from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from crypto_ai_system.operator_commands.venue_control import SUPPORTED_VENUES, VenueControlStore
from crypto_ai_system.ops.v5_venue_control_status import build_v5_venue_control_status


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _parse_dt(value: Any) -> datetime | None:
    if not value:
        return None
    try:
        text = str(value)
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        dt = datetime.fromisoformat(text)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        return None


@dataclass(frozen=True)
class VenueControlIncident:
    name: str
    severity: str
    status: str
    detail: str
    recommended_action: str
    data: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _severity_rank(severity: str) -> int:
    return {"low": 1, "medium": 2, "high": 3, "critical": 4}.get(str(severity).lower(), 0)


def _root_from_data_path(data_path: Path | None = None, storage_path: Path | None = None) -> Path:
    if data_path is not None and data_path.name == "data":
        return data_path.parent
    if storage_path is not None and storage_path.name == "storage":
        return storage_path.parent
    return Path(".")


def build_v5_venue_control_incident_status(
    *,
    root: str | Path | None = None,
    data_dir: str | Path | None = None,
    storage_dir: str | Path | None = None,
    disabled_threshold_minutes: int = 120,
    selected_venue: str | None = None,
    write_output: bool = False,
    now: datetime | None = None,
) -> Dict[str, Any]:
    """Escalate local venue-control state into an incident/recovery signal.

    This is a read-only automation layer. It never enables venues, never calls
    venue APIs, and never executes recovery actions. It only converts local
    `/disable-venue` state into incident severity and recovery-plan linkage.
    """
    root_path = Path(root) if root is not None else _root_from_data_path(
        Path(data_dir) if data_dir else None,
        Path(storage_dir) if storage_dir else None,
    )
    now_dt = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    store = VenueControlStore(root_path)
    raw = store.read()
    disabled = sorted({str(v).lower() for v in (raw.get("disabled_venues") or []) if str(v).lower() in SUPPORTED_VENUES})
    enabled = sorted(v for v in SUPPORTED_VENUES if v not in set(disabled))
    status_snapshot = build_v5_venue_control_status(root=root_path, selected_venue=selected_venue, write_output=write_output)

    incidents: List[VenueControlIncident] = []
    updated_at = raw.get("updated_at")
    updated_dt = _parse_dt(updated_at)
    disabled_minutes: float | None = None
    if updated_dt is not None and disabled:
        disabled_minutes = max(0.0, (now_dt - updated_dt).total_seconds() / 60.0)

    if raw.get("corrupt_file_fail_closed"):
        incidents.append(VenueControlIncident(
            name="venue_control_file_corrupt",
            severity="critical",
            status="OPEN",
            detail="Venue control file is unreadable. Failing closed for all venue routing.",
            recommended_action="Inspect storage/latest/venue_control_status.json, restore from audit, then rerun venue-control validation.",
            data={"raw_status": raw},
        ))

    if disabled and not enabled:
        incidents.append(VenueControlIncident(
            name="all_venues_disabled_by_operator",
            severity="critical",
            status="OPEN",
            detail="All execution venues are locally disabled. Hot Path cannot route any candidate.",
            recommended_action="Run /recover, verify venue health one by one, then /enable-venue CONFIRM_EMERGENCY_COMMAND <venue>.",
            data={"disabled_venues": disabled, "disabled_duration_minutes": disabled_minutes},
        ))
    elif disabled:
        severity = "high" if disabled_minutes is not None and disabled_minutes >= float(disabled_threshold_minutes) else "medium"
        detail = "One or more venues are locally disabled."
        if severity == "high":
            detail = f"One or more venues have been locally disabled for at least {disabled_threshold_minutes} minutes."
        incidents.append(VenueControlIncident(
            name="venue_disabled_duration_watch",
            severity=severity,
            status="OPEN",
            detail=detail,
            recommended_action="Run /incident and /recover; verify affected venue health before enabling it again.",
            data={
                "disabled_venues": disabled,
                "enabled_venues": enabled,
                "disabled_duration_minutes": disabled_minutes,
                "disabled_threshold_minutes": disabled_threshold_minutes,
            },
        ))

    selected = str(selected_venue).lower() if selected_venue else None
    if selected and selected in set(disabled):
        incidents.append(VenueControlIncident(
            name="selected_venue_disabled_by_operator",
            severity="high",
            status="OPEN",
            detail=f"Selected venue {selected} is disabled by local operator control.",
            recommended_action="Allow VenueRouter to select a backup venue or verify and re-enable the selected venue.",
            data={"selected_venue": selected, "disabled_venues": disabled},
        ))

    max_rank = max([_severity_rank(i.severity) for i in incidents] or [0])
    if max_rank >= 4:
        incident_status = "VENUE_CONTROL_INCIDENT_CRITICAL"
        recovery_required = True
    elif max_rank >= 3:
        incident_status = "VENUE_CONTROL_INCIDENT_DEGRADED"
        recovery_required = True
    elif max_rank >= 2:
        incident_status = "VENUE_CONTROL_INCIDENT_MONITORING"
        recovery_required = False
    else:
        incident_status = "NO_VENUE_CONTROL_INCIDENT"
        recovery_required = False

    recovery_actions = []
    if incidents:
        recovery_actions.append({
            "name": "build_recovery_plan",
            "command": "python run_step184_v5_incident_recovery_validation.py or /recover",
            "reason": "Venue control incident findings are present.",
            "safe_to_auto_run": False,
            "operator_required": True,
        })
        for venue in disabled:
            recovery_actions.append({
                "name": f"verify_{venue}_before_enable",
                "command": f"/enable-venue CONFIRM_EMERGENCY_COMMAND {venue}",
                "reason": f"{venue} is locally disabled and must be verified before re-enable.",
                "safe_to_auto_run": False,
                "operator_required": True,
            })

    payload: Dict[str, Any] = {
        "status": incident_status,
        "severity": "critical" if max_rank >= 4 else "high" if max_rank >= 3 else "medium" if max_rank >= 2 else "none",
        "incident_count": len(incidents),
        "incidents": [i.to_dict() for i in incidents],
        "disabled_venues": disabled,
        "enabled_venues": enabled,
        "selected_venue": selected,
        "selected_venue_disabled": bool(selected and selected in set(disabled)),
        "disabled_duration_minutes": disabled_minutes,
        "disabled_threshold_minutes": disabled_threshold_minutes,
        "recovery_required": recovery_required,
        "recovery_plan_linked": bool(incidents),
        "recovery_actions": recovery_actions,
        "venue_control_status": status_snapshot,
        "safety": {
            "read_only_automation": True,
            "local_control_only": True,
            "auto_recovery_execute": False,
            "live_order_executed": False,
            "real_adapter_call_performed": False,
            "telegram_real_send": False,
        },
        "timestamp": utc_now_iso(),
    }
    if write_output:
        latest = root_path / "storage" / "latest"
        latest.mkdir(parents=True, exist_ok=True)
        (latest / "v5_venue_control_incident_status.json").write_text(
            json.dumps(payload, indent=2, sort_keys=True, default=str),
            encoding="utf-8",
        )
        (latest / "v5_venue_control_recovery_linkage.json").write_text(
            json.dumps({
                "status": "VENUE_CONTROL_RECOVERY_LINKAGE_CREATED" if incidents else "VENUE_CONTROL_RECOVERY_LINKAGE_NOT_REQUIRED",
                "recovery_required": recovery_required,
                "recovery_actions": recovery_actions,
                "live_order_executed": False,
                "real_adapter_call_performed": False,
                "timestamp": utc_now_iso(),
            }, indent=2, sort_keys=True, default=str),
            encoding="utf-8",
        )
    return payload
