from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True)
class DeadLetterRecord:
    timestamp: str
    reason: str
    event: dict[str, Any]
    error: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class DeadLetterQueue:
    def __init__(self, path: str | Path = "data/events/dead_letter.jsonl") -> None:
        self.path = Path(path)

    def append(self, *, event: Mapping[str, Any], reason: str, error: str | None = None, metadata: Mapping[str, Any] | None = None) -> DeadLetterRecord:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        record = DeadLetterRecord(
            timestamp=utc_now_iso(),
            reason=reason,
            event=dict(event),
            error=error,
            metadata=dict(metadata or {}),
        )
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record.to_dict(), ensure_ascii=False, sort_keys=True, default=str) + "\n")
        return record
