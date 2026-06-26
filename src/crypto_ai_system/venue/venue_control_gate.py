from __future__ import annotations

from pathlib import Path
from typing import Any, Iterable, Mapping

from crypto_ai_system.operator_commands.venue_control import SUPPORTED_VENUES, VenueControlStore

PASS = "PASS"
FAIL = "FAIL"


def _cfg_get(cfg: Any, path: str, default: Any = None) -> Any:
    if cfg is None:
        return default
    getter = getattr(cfg, "get", None)
    if callable(getter):
        try:
            return getter(path, default)
        except Exception:
            return default
    if isinstance(cfg, Mapping):
        node: Any = cfg
        for part in path.split("."):
            if not isinstance(node, Mapping) or part not in node:
                return default
            node = node[part]
        return node
    return default


def _root_from_cfg(cfg: Any = None, root: str | Path | None = None) -> Path:
    if root is not None:
        return Path(root)
    cfg_root = getattr(cfg, "root", None)
    if cfg_root:
        return Path(cfg_root)
    configured = _cfg_get(cfg, "project_root", None)
    if configured:
        return Path(configured)
    return Path(".")


def normalize_venue(venue: Any) -> str | None:
    if venue is None:
        return None
    normalized = str(venue).strip().lower().replace("_", "-")
    if normalized == "hyper":
        normalized = "hyperliquid"
    return normalized or None


class VenueControlGate:
    """Fail-closed gate that applies local operator venue control flags.

    Step184 introduced local `/disable-venue` and `/enable-venue` commands. Step185
    connects those local control flags to the Hot Path, VenueHealthGate, and
    VenueRouter. This gate never calls venue APIs. It only reads the local
    `venue_control_status.json` control file and blocks disabled venues.
    """

    def __init__(self, cfg: Any = None, root: str | Path | None = None) -> None:
        self.cfg = cfg
        self.root = _root_from_cfg(cfg, root)
        self.store = VenueControlStore(self.root)

    def read_status(self) -> dict[str, Any]:
        return self.store.read()

    def disabled_venues(self) -> set[str]:
        payload = self.read_status()
        return {str(v).lower() for v in (payload.get("disabled_venues") or [])}

    def is_disabled(self, venue: Any) -> bool:
        normalized = normalize_venue(venue)
        if normalized is None:
            return True
        if normalized not in SUPPORTED_VENUES:
            return True
        return normalized in self.disabled_venues()

    def filter_snapshots(self, snapshots: Iterable[Mapping[str, Any]] | None) -> list[dict[str, Any]]:
        disabled = self.disabled_venues()
        filtered: list[dict[str, Any]] = []
        for item in snapshots or []:
            snap = dict(item)
            venue = normalize_venue(snap.get("venue"))
            if venue is None or venue in disabled:
                continue
            filtered.append(snap)
        return filtered

    def evaluate(
        self,
        *,
        selected_venue: str | None,
        candidate_venues: Iterable[str] | None = None,
        venue_snapshots: Iterable[Mapping[str, Any]] | None = None,
        mode: str = "paper",
    ) -> dict[str, Any]:
        payload = self.read_status()
        disabled = {str(v).lower() for v in (payload.get("disabled_venues") or [])}
        snapshot_venues = [normalize_venue(s.get("venue")) for s in (venue_snapshots or [])]
        candidates = [normalize_venue(v) for v in (candidate_venues or [])]
        candidates.extend(v for v in snapshot_venues if v)
        candidates = [v for v in candidates if v in SUPPORTED_VENUES]
        selected = normalize_venue(selected_venue)

        block_reasons: list[str] = []
        warnings: list[str] = []
        if payload.get("corrupt_file_fail_closed"):
            block_reasons.append("VENUE_CONTROL_FILE_CORRUPT_FAIL_CLOSED")
        if selected and selected in disabled:
            block_reasons.append("VENUE_DISABLED_BY_OPERATOR")
        if selected and selected not in SUPPORTED_VENUES:
            block_reasons.append("UNSUPPORTED_EXECUTION_VENUE")
        if not selected:
            warnings.append("VENUE_CONTROL_NO_SELECTED_VENUE")

        enabled_candidates = sorted({v for v in candidates if v and v not in disabled})
        if candidates and not enabled_candidates:
            block_reasons.append("ALL_CANDIDATE_VENUES_DISABLED_BY_OPERATOR")

        passed = not block_reasons
        return {
            "name": "VenueControlGate",
            "passed": passed,
            "status": PASS if passed else FAIL,
            "block_reasons": sorted(set(block_reasons)),
            "warnings": warnings,
            "details": {
                "mode": mode,
                "selected_venue": selected,
                "disabled_venues": sorted(disabled),
                "enabled_candidate_venues": enabled_candidates,
                "venue_control_updated_at": payload.get("updated_at"),
                "local_control_only": True,
                "live_order_executed": False,
                "real_adapter_call_performed": False,
            },
        }
