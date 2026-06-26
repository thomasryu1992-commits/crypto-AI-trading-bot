from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_json(value: Any) -> str:
    try:
        return str(value)
    except Exception:
        return "<unserializable>"


@dataclass(frozen=True)
class StoreWriteResult:
    store_name: str
    path: str
    status: str
    written: bool
    record_id: str | None = None
    decision_type: str | None = None
    errors: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class BaseJsonlStore:
    """Append-only JSONL store used by the Cold Path.

    These stores are intentionally not used inside the Hot Path. Hot Path code
    publishes EventEnvelope objects; StoreWriterWorker consumes those events and
    writes normalized records here.
    """

    store_name = "base_store"
    file_name = "base_store.jsonl"
    required_fields: tuple[str, ...] = ()

    def __init__(self, store_dir: str | Path = "data/stores") -> None:
        self.store_dir = Path(store_dir)
        self.path = self.store_dir / self.file_name

    def normalize(self, event: Mapping[str, Any]) -> dict[str, Any]:
        payload = dict(event.get("payload") or {})
        return {
            "store_schema_version": f"{self.store_name}_v1",
            "stored_at": utc_now_iso(),
            "event_id": event.get("event_id"),
            "event_type": event.get("event_type"),
            "event_timestamp": event.get("timestamp"),
            "correlation_id": event.get("correlation_id"),
            "source": event.get("source"),
            "payload": payload,
        }

    def validate_record(self, record: Mapping[str, Any]) -> list[str]:
        errors: list[str] = []
        for key in self.required_fields:
            if record.get(key) in (None, ""):
                errors.append(f"missing_required_field:{key}")
        return errors

    def append_event(self, event: Mapping[str, Any]) -> StoreWriteResult:
        record = self.normalize(event)
        errors = self.validate_record(record)
        if errors:
            return StoreWriteResult(self.store_name, str(self.path), "VALIDATION_FAILED", False, errors=errors)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False, sort_keys=True, default=_safe_json) + "\n")
        return StoreWriteResult(
            self.store_name,
            str(self.path),
            "WRITTEN",
            True,
            record_id=str(record.get("record_id") or record.get("event_id") or ""),
            decision_type=str(record.get("decision_type")) if record.get("decision_type") else None,
        )

    def read_all(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        rows: list[dict[str, Any]] = []
        with self.path.open("r", encoding="utf-8") as fh:
            for line in fh:
                text = line.strip()
                if text:
                    rows.append(json.loads(text))
        return rows

    def count(self) -> int:
        return len(self.read_all())


def event_payload(event: Mapping[str, Any]) -> dict[str, Any]:
    return dict(event.get("payload") or {})


def nested_get(data: Mapping[str, Any], *keys: str, default: Any = None) -> Any:
    node: Any = data
    for key in keys:
        if not isinstance(node, Mapping):
            return default
        node = node.get(key)
    return default if node is None else node
