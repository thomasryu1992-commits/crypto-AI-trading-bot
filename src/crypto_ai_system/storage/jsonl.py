from __future__ import annotations

import json
import stat
from pathlib import Path
from typing import Any, Dict

from crypto_ai_system.utils.time import utc_now_iso


def _make_writable(path: Path) -> None:
    try:
        if path.exists():
            path.chmod(path.stat().st_mode | stat.S_IWRITE)
    except Exception:
        pass


def _fallback_path(path: Path) -> Path:
    return path.with_name(path.stem + "_fallback" + path.suffix)


def append_jsonl(path: str | Path, event: Dict[str, Any]) -> None:
    """Append a JSONL event without letting telemetry break the pipeline.

    Extended Step151E~157E modules use this helper. On Windows, extracted ZIP
    files can become read-only or the target can be locked by an editor. Event
    logging is non-critical, so this function retries after clearing the write
    bit and then falls back to a sibling *_fallback.jsonl file.
    """
    p = Path(path)
    payload = {'ts': utc_now_iso(), **event}

    def _write(target: Path) -> None:
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists() and target.is_dir():
            raise PermissionError(f"JSONL target is a directory: {target}")
        with target.open('a', encoding='utf-8') as f:
            f.write(json.dumps(payload, ensure_ascii=False, default=str) + '\n')

    try:
        _write(p)
        return
    except PermissionError:
        _make_writable(p)
        try:
            _write(p)
            return
        except Exception:
            _write(_fallback_path(p))
    except Exception:
        try:
            _write(_fallback_path(p))
        except Exception:
            # Do not crash data collection/backtesting because telemetry failed.
            return
