from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

SUPPORTED_VENUES = {"extended", "hyperliquid", "standx"}


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class VenueControlStore:
    """Local venue enable/disable intent store.

    This never calls venue APIs. It only writes local control flags that later
    gates can consume to block routing to a venue.
    """

    def __init__(self, root: str | Path = ".") -> None:
        self.root = Path(root)
        self.path = self.root / "storage" / "latest" / "venue_control_status.json"
        self.audit_path = self.root / "data" / "events" / "venue_control_audit.jsonl"

    def read(self) -> Dict[str, Any]:
        if not self.path.exists():
            return {"disabled_venues": [], "venue_status": {}, "updated_at": None}
        try:
            payload = json.loads(self.path.read_text(encoding="utf-8"))
            payload.setdefault("disabled_venues", [])
            payload.setdefault("venue_status", {})
            return payload
        except Exception:
            return {
                "disabled_venues": sorted(SUPPORTED_VENUES),
                "venue_status": {v: "disabled_fail_closed_corrupt_control_file" for v in sorted(SUPPORTED_VENUES)},
                "updated_at": None,
                "corrupt_file_fail_closed": True,
            }

    def disable(self, venue: str, reason: str = "operator_requested", operator_id: str = "unknown") -> Dict[str, Any]:
        normalized = self._normalize_venue(venue)
        payload = self.read()
        disabled = set(payload.get("disabled_venues") or [])
        disabled.add(normalized)
        payload["disabled_venues"] = sorted(disabled)
        payload.setdefault("venue_status", {})[normalized] = "disabled"
        payload["last_action"] = "disable_venue"
        payload["last_action_reason"] = reason
        payload["operator_id"] = operator_id
        payload["updated_at"] = utc_now_iso()
        self._write(payload)
        self._audit({"event_type": "venue.disabled", "venue": normalized, "reason": reason, "operator_id": operator_id})
        return payload

    def enable(self, venue: str, reason: str = "operator_requested", operator_id: str = "unknown") -> Dict[str, Any]:
        normalized = self._normalize_venue(venue)
        payload = self.read()
        disabled = set(payload.get("disabled_venues") or [])
        disabled.discard(normalized)
        payload["disabled_venues"] = sorted(disabled)
        payload.setdefault("venue_status", {})[normalized] = "enabled"
        payload["last_action"] = "enable_venue"
        payload["last_action_reason"] = reason
        payload["operator_id"] = operator_id
        payload["updated_at"] = utc_now_iso()
        self._write(payload)
        self._audit({"event_type": "venue.enabled", "venue": normalized, "reason": reason, "operator_id": operator_id})
        return payload

    def is_disabled(self, venue: str) -> bool:
        try:
            return self._normalize_venue(venue) in set(self.read().get("disabled_venues") or [])
        except ValueError:
            return True

    def _normalize_venue(self, venue: str) -> str:
        normalized = (venue or "").strip().lower().replace("_", "-")
        if normalized == "hyper":
            normalized = "hyperliquid"
        if normalized not in SUPPORTED_VENUES:
            raise ValueError(f"unsupported_venue:{venue}")
        return normalized

    def _write(self, payload: Dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")

    def _audit(self, event: Dict[str, Any]) -> None:
        self.audit_path.parent.mkdir(parents=True, exist_ok=True)
        record = {"timestamp": utc_now_iso(), **event, "live_order_executed": False, "real_adapter_call_performed": False}
        with self.audit_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, sort_keys=True) + "\n")
