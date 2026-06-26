from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping

from crypto_ai_system.operator_commands.venue_control import SUPPORTED_VENUES, VenueControlStore


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _root_from_data_path(data_path: Path | None = None, storage_path: Path | None = None) -> Path:
    if data_path is not None:
        data_path = Path(data_path)
        if data_path.name == "data":
            return data_path.parent
    if storage_path is not None:
        storage_path = Path(storage_path)
        if storage_path.name == "storage":
            return storage_path.parent
    return Path(".")


@dataclass(frozen=True)
class V5VenueControlStatus:
    status: str
    disabled_venues: list[str]
    enabled_venues: list[str]
    selected_venue: str | None
    selected_venue_disabled: bool
    all_venues_disabled: bool
    venue_control_updated_at: str | None
    local_control_only: bool = True
    live_order_executed: bool = False
    real_adapter_call_performed: bool = False
    generated_at_utc: str = field(default_factory=utc_now_iso)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def build_v5_venue_control_status(
    *,
    root: str | Path | None = None,
    data_dir: str | Path | None = None,
    storage_dir: str | Path | None = None,
    selected_venue: str | None = None,
    write_output: bool = False,
) -> dict[str, Any]:
    root_path = Path(root) if root is not None else _root_from_data_path(Path(data_dir) if data_dir else None, Path(storage_dir) if storage_dir else None)
    payload = VenueControlStore(root_path).read()
    disabled = sorted({str(v).lower() for v in (payload.get("disabled_venues") or []) if str(v).lower() in SUPPORTED_VENUES})
    enabled = sorted(v for v in SUPPORTED_VENUES if v not in set(disabled))
    selected = str(selected_venue).lower() if selected_venue else None
    selected_disabled = bool(selected and selected in set(disabled))
    status = "VENUE_CONTROL_ALL_DISABLED" if not enabled else ("VENUE_CONTROL_SELECTED_DISABLED" if selected_disabled else "VENUE_CONTROL_OK")
    result = V5VenueControlStatus(
        status=status,
        disabled_venues=disabled,
        enabled_venues=enabled,
        selected_venue=selected,
        selected_venue_disabled=selected_disabled,
        all_venues_disabled=not bool(enabled),
        venue_control_updated_at=payload.get("updated_at"),
    ).to_dict()
    result["raw_venue_control_status"] = payload
    if write_output:
        out_root = root_path
        latest = out_root / "storage" / "latest"
        latest.mkdir(parents=True, exist_ok=True)
        (latest / "v5_venue_control_status_report.json").write_text(
            json.dumps(result, indent=2, sort_keys=True, default=str),
            encoding="utf-8",
        )
    return result
