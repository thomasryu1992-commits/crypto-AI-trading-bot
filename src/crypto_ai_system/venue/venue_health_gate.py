from __future__ import annotations

from typing import Any, Iterable, Mapping

from crypto_ai_system.auth.auth_health_monitor import evaluate_standx_auth_health

from .venue_control_gate import VenueControlGate, normalize_venue
from .venue_health_monitor import evaluate_venue_health

PASS = "PASS"
FAIL = "FAIL"


def _clean(values: Iterable[Any]) -> list[str]:
    return sorted({str(v) for v in values if str(v)})


class VenueHealthGate:
    """Fast venue health gate for the v5 Hot Path parallel group.

    This module intentionally does not import from `crypto_ai_system.runtime` to
    avoid circular imports when users import `crypto_ai_system.venue` directly.
    """

    def __init__(self, cfg: Any = None, root: str | None = None) -> None:
        self.cfg = cfg
        self.venue_control_gate = VenueControlGate(cfg=cfg, root=root)

    def evaluate(
        self,
        *,
        venue_snapshots: Iterable[Mapping[str, Any]] | None,
        selected_venue: str | None,
        mode: str = "paper",
    ) -> dict[str, Any]:
        snapshots = [dict(x) for x in (venue_snapshots or [])]
        if not snapshots:
            return {
                "name": "VenueHealthGate",
                "passed": False,
                "status": FAIL,
                "block_reasons": ["VENUE_DATA_MISSING"],
                "warnings": [],
                "details": {"selected_venue": selected_venue},
            }
        selected = None
        for item in snapshots:
            if normalize_venue(item.get("venue")) == normalize_venue(selected_venue):
                selected = item
                break
        selected = selected or snapshots[0]

        control = self.venue_control_gate.evaluate(
            selected_venue=str(selected.get("venue") or selected_venue or ""),
            venue_snapshots=snapshots,
            mode=mode,
        )
        status = evaluate_venue_health(selected, mode=mode)
        reasons = list(status.block_reasons)
        warnings = list(status.warnings)
        details = status.to_dict()
        details["venue_control"] = control.get("details", {})
        if not bool(control.get("passed", False)):
            reasons.extend(control.get("block_reasons") or ["VENUE_CONTROL_BLOCKED"])
        warnings.extend(control.get("warnings") or [])
        if str(selected.get("venue") or "").lower() == "standx":
            auth = evaluate_standx_auth_health(selected, cfg=selected.get("standx_auth_config") or {}, mode=mode).to_dict()
            details["standx_auth_health"] = auth
            if not bool(auth.get("healthy", False)):
                reasons.extend(auth.get("block_reasons") or ["STANDX_AUTH_BLOCKED"])
            warnings.extend(auth.get("warnings") or [])
        passed = bool(status.healthy and not reasons)
        return {
            "name": "VenueHealthGate",
            "passed": passed,
            "status": PASS if passed else FAIL,
            "block_reasons": _clean(reasons),
            "warnings": list(warnings),
            "details": details,
        }
