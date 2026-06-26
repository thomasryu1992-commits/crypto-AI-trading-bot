from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping

STRATEGY_STATUSES = {
    "candidate_created",
    "paper_test",
    "shadow_test",
    "limited_live_test",
    "approved_live",
    "deprecated",
}


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True)
class StrategyVersionRecord:
    strategy_id: str
    strategy_version: str
    status: str
    rule_config: dict[str, Any] = field(default_factory=dict)
    risk_config: dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=utc_now_iso)
    updated_at: str = field(default_factory=utc_now_iso)
    approved_live: bool = False
    auto_live_apply: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class StrategyVersionRegistry:
    def __init__(self, path: str | Path = "data/feedback/strategy_version_registry.json") -> None:
        self.path = Path(path)

    def load(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        return json.loads(self.path.read_text(encoding="utf-8"))

    def save(self, records: list[Mapping[str, Any]]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps([dict(r) for r in records], ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")

    def register(self, record: StrategyVersionRecord | Mapping[str, Any]) -> dict[str, Any]:
        data = record.to_dict() if isinstance(record, StrategyVersionRecord) else dict(record)
        status = str(data.get("status") or "")
        if status not in STRATEGY_STATUSES:
            raise ValueError(f"invalid_strategy_status:{status}")
        data["approved_live"] = status == "approved_live"
        data["auto_live_apply"] = False
        data["updated_at"] = utc_now_iso()
        records = [r for r in self.load() if not (r.get("strategy_id") == data.get("strategy_id") and r.get("strategy_version") == data.get("strategy_version"))]
        records.append(data)
        self.save(records)
        return data

    def can_create_live_order(self, strategy_id: str, strategy_version: str) -> bool:
        for rec in self.load():
            if rec.get("strategy_id") == strategy_id and rec.get("strategy_version") == strategy_version:
                return rec.get("status") == "approved_live" and bool(rec.get("approved_live"))
        return False

    def get(self, strategy_id: str, strategy_version: str) -> dict[str, Any] | None:
        for rec in self.load():
            if rec.get("strategy_id") == strategy_id and rec.get("strategy_version") == strategy_version:
                return rec
        return None
