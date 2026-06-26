from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

from notify.telegram_sender import send_daily_report_from_file
from notify.telegram_send_approval import build_blocked_delivery_result, build_telegram_send_approval_status


DEFAULT_MESSAGE_FILENAME = "telegram_daily_report_message.txt"
DEFAULT_RESULT_FILENAME = "telegram_daily_report_delivery_result.json"
DEFAULT_LATEST_RESULT_FILENAME = "latest/telegram_delivery_latest.json"


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def env_bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "y", "on", "enabled"}


def env_str(name: str, default: str = "") -> str:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    return raw.strip()


def load_text(path: Path) -> str:
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8", errors="replace")


def write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8")


def normalize_delivery_mode(mode: Optional[str] = None) -> str:
    candidate = (mode or env_str("TELEGRAM_DELIVERY_MODE", "")).strip().lower()
    if not candidate:
        candidate = "dry_run" if env_bool("TELEGRAM_DRY_RUN", True) else "send"
    if candidate in {"dryrun", "dry-run", "preview", "test"}:
        return "dry_run"
    if candidate in {"send", "live", "real"}:
        return "send"
    if candidate in {"off", "disable", "disabled", "none"}:
        return "disabled"
    return "dry_run"


def build_dry_run_delivery_result(
    message: str,
    *,
    storage_dir: str | Path = "storage",
    reason: str = "telegram_dry_run_enabled",
) -> Dict[str, Any]:
    storage_path = Path(storage_dir)
    return {
        "name": "TELEGRAM_DRY_RUN_DELIVERY",
        "status": "DRY_RUN_READY",
        "ok": True,
        "delivery_mode": "dry_run",
        "sent": False,
        "reason": reason,
        "message_length": len(message),
        "message_preview": message[:1200],
        "message_path": str(storage_path / DEFAULT_MESSAGE_FILENAME),
        "timestamp_utc": now_utc(),
    }


def deliver_daily_telegram_report(
    *,
    storage_dir: str | Path = "storage",
    message_filename: str = DEFAULT_MESSAGE_FILENAME,
    result_filename: str = DEFAULT_RESULT_FILENAME,
    latest_result_filename: str = DEFAULT_LATEST_RESULT_FILENAME,
    mode: Optional[str] = None,
) -> Dict[str, Any]:
    """Deliver the built daily Telegram report with a safe dry-run default.

    - dry_run: never calls Telegram network; writes preview/result files.
    - send: delegates to the existing Telegram sender.
    - disabled: records a no-op result.
    """
    storage_path = Path(storage_dir)
    storage_path.mkdir(parents=True, exist_ok=True)
    message_path = storage_path / message_filename
    result_path = storage_path / result_filename
    latest_result_path = storage_path / latest_result_filename
    delivery_mode = normalize_delivery_mode(mode)
    message = load_text(message_path)

    if delivery_mode == "disabled":
        result = {
            "name": "TELEGRAM_DELIVERY",
            "status": "DISABLED",
            "ok": True,
            "delivery_mode": "disabled",
            "sent": False,
            "message_length": len(message),
            "message_path": str(message_path),
            "timestamp_utc": now_utc(),
        }
    elif delivery_mode == "send":
        approval_status = build_telegram_send_approval_status(
            storage_dir=storage_path,
            requested_mode="send",
            write_output=True,
        )
        if not approval_status.get("approved"):
            result = build_blocked_delivery_result(
                approval_status=approval_status,
                message=message,
                storage_dir=storage_path,
                message_path=message_path,
            )
        else:
            result = send_daily_report_from_file(
                storage_dir=storage_path,
                message_filename=message_filename,
                result_filename=result_filename,
            )
            result["delivery_mode"] = "send"
            result["sent"] = bool(result.get("ok")) and result.get("status") == "SENT"
            result["approval_gate_applied"] = True
            result["approval_status"] = approval_status
    else:
        if not message.strip():
            result = {
                "name": "TELEGRAM_DRY_RUN_DELIVERY",
                "status": "MESSAGE_EMPTY",
                "ok": False,
                "delivery_mode": "dry_run",
                "sent": False,
                "message_length": 0,
                "message_path": str(message_path),
                "timestamp_utc": now_utc(),
            }
        else:
            result = build_dry_run_delivery_result(message, storage_dir=storage_path)

    write_json(result_path, result)
    write_json(latest_result_path, result)
    return result
