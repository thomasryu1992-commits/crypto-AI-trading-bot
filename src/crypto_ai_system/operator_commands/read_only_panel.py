from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

from .venue_control import VenueControlStore, SUPPORTED_VENUES


def _read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {"error": "unreadable_json", "path": str(path)}


def _read_text(path: Path, max_chars: int = 4000) -> str:
    if not path.exists():
        return ""
    try:
        return path.read_text(encoding="utf-8")[:max_chars]
    except Exception:
        return ""


class OperatorReadOnlyPanel:
    def __init__(self, root: str | Path = ".") -> None:
        self.root = Path(root)
        self.latest = self.root / "storage" / "latest"
        self.data = self.root / "data"

    def health(self) -> Dict[str, Any]:
        readiness = _read_json(self.latest / "v5_production_readiness_result.json", {})
        cutover = _read_json(self.latest / "v5_production_cutover_checklist.json", {})
        daily = _read_json(self.latest / "v5_daily_operation_summary.json", {})
        kill = _read_json(self.latest / "kill_switch_status.json", {"kill_switch_active": False})
        return {
            "system": "crypto_ai_system_v5",
            "readiness_status": readiness.get("status") or readiness.get("readiness_status") or "UNKNOWN",
            "cutover_status": cutover.get("status") or cutover.get("cutover_status") or "UNKNOWN",
            "daily_operation_status": daily.get("status") or daily.get("daily_operation_status") or "UNKNOWN",
            "kill_switch_active": bool(kill.get("kill_switch_active", False)),
            "live_order_executed": False,
            "live_trading_enabled": False,
            "telegram_real_send": False,
        }

    def position(self) -> Dict[str, Any]:
        trading_cycle = _read_json(self.latest / "trading_cycle_result.json", {})
        return {
            "mode": "read_only",
            "live_position_query_performed": False,
            "live_position_mutation_performed": False,
            "position_source": "local_snapshot_only",
            "snapshot": trading_cycle.get("position") or trading_cycle.get("paper_position") or {},
        }

    def orders(self) -> Dict[str, Any]:
        lifecycle_path = self.data / "stores" / "order_lifecycle_store.jsonl"
        rows: List[Dict[str, Any]] = []
        if lifecycle_path.exists():
            for line in lifecycle_path.read_text(encoding="utf-8").splitlines()[-20:]:
                try:
                    rows.append(json.loads(line))
                except Exception:
                    continue
        return {
            "mode": "read_only",
            "live_order_query_performed": False,
            "live_order_mutation_performed": False,
            "order_lifecycle_events": rows,
        }

    def feedback(self) -> Dict[str, Any]:
        report = _read_text(self.data / "feedback" / "daily_strategy_feedback_report.md")
        registry = _read_json(self.data / "feedback" / "strategy_version_registry.json", {})
        return {
            "mode": "read_only",
            "report_available": bool(report),
            "report_preview": report[:1200],
            "strategy_registry": registry,
        }


# Step186 extension: expose venue control status to read-only panels.
def _panel_venue_control(self) -> Dict[str, Any]:
    store = VenueControlStore(self.root)
    payload = store.read()
    disabled = sorted({str(v).lower() for v in (payload.get("disabled_venues") or []) if str(v).lower() in SUPPORTED_VENUES})
    enabled = sorted(v for v in SUPPORTED_VENUES if v not in set(disabled))
    return {
        "mode": "read_only",
        "status": "VENUE_CONTROL_ALL_DISABLED" if not enabled else "VENUE_CONTROL_OK",
        "disabled_venues": disabled,
        "enabled_venues": enabled,
        "updated_at": payload.get("updated_at"),
        "local_control_only": True,
        "live_order_executed": False,
        "real_adapter_call_performed": False,
        "raw_status": payload,
    }

OperatorReadOnlyPanel.venue_control = _panel_venue_control

# Step187 extension: expose automated venue-control incident status.
def _panel_venue_control_incident(self) -> Dict[str, Any]:
    from crypto_ai_system.ops.v5_venue_control_incident_automation import build_v5_venue_control_incident_status

    return {
        "mode": "read_only",
        "venue_control_incident": build_v5_venue_control_incident_status(root=self.root, write_output=True),
        "live_order_executed": False,
        "real_adapter_call_performed": False,
        "telegram_real_send": False,
    }

OperatorReadOnlyPanel.venue_control_incident = _panel_venue_control_incident
