from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

from crypto_ai_system.storage.jsonl import append_jsonl


def enqueue_retry(queue_path: str | Path, payload: Dict[str, Any], reason: str) -> None:
    append_jsonl(queue_path, {'type': 'spreadsheet_retry', 'reason': reason, 'payload': payload})
