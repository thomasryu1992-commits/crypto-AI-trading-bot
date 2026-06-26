from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping


class OrderLifecycleStore:
    """Cold Path JSONL store for lifecycle events."""

    def __init__(self, path: str | Path = "data/stores/order_lifecycle_store.jsonl") -> None:
        self.path = Path(path)

    def append(self, lifecycle_event: Mapping[str, Any]) -> dict[str, Any]:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        data = dict(lifecycle_event or {})
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(data, ensure_ascii=False, sort_keys=True, default=str) + "\n")
        return {"ok": True, "path": str(self.path), "state": data.get("state"), "event_type": data.get("event_type")}

    def read_all(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        return [json.loads(line) for line in self.path.read_text(encoding="utf-8").splitlines() if line.strip()]
