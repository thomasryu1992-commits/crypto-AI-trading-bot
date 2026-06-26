from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Mapping, Optional

DEFAULT_APPROVAL_FILENAME = "latest/telegram_send_approval_status.json"
DEFAULT_REQUIRED_PHRASE = "APPROVE_TELEGRAM_SEND"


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


def write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8")


def read_json(path: Path, default: Any = None) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def mask_secret(value: str) -> str:
    if not value:
        return ""
    if len(value) <= 10:
        return "***"
    return value[:6] + "..." + value[-4:]


def _readiness_ready(storage_path: Path) -> bool:
    readiness = read_json(storage_path / "latest" / "production_readiness_result.json", {})
    return isinstance(readiness, Mapping) and readiness.get("status") == "READY"


def build_telegram_send_approval_status(
    *,
    storage_dir: str | Path = "storage",
    requested_mode: Optional[str] = None,
    write_output: bool = True,
) -> Dict[str, Any]:
    """Evaluate whether an actual Telegram send is approved.

    The approval gate is intentionally independent from Telegram credentials. A valid
    token and chat id are necessary, but not sufficient. Actual sends require an
    explicit boolean approval and a matching approval phrase.
    """
    storage_path = Path(storage_dir)
    mode = (requested_mode or env_str("TELEGRAM_DELIVERY_MODE", "dry_run")).strip().lower()
    token = env_str("TELEGRAM_BOT_TOKEN", "")
    chat_id = env_str("TELEGRAM_CHAT_ID", "")
    required_phrase = env_str("TELEGRAM_SEND_APPROVAL_REQUIRED_PHRASE", DEFAULT_REQUIRED_PHRASE)
    provided_phrase = env_str("TELEGRAM_SEND_APPROVAL_PHRASE", "")
    approval_enabled = env_bool("TELEGRAM_SEND_APPROVED", False)
    require_ready = env_bool("TELEGRAM_SEND_REQUIRE_PRODUCTION_READY", True)
    production_ready = _readiness_ready(storage_path)

    checks = {
        "delivery_mode_is_send": mode == "send",
        "telegram_enabled": env_bool("TELEGRAM_ENABLED", False),
        "token_present": bool(token),
        "chat_id_present": bool(chat_id),
        "manual_approval_true": approval_enabled,
        "approval_phrase_matches": bool(required_phrase) and provided_phrase == required_phrase,
        "production_ready_or_not_required": production_ready or not require_ready,
    }
    missing = [name for name, ok in checks.items() if not ok]
    approved = mode == "send" and not missing
    result = {
        "name": "TELEGRAM_SEND_APPROVAL_STATUS",
        "approved": approved,
        "status": "APPROVED" if approved else "BLOCKED",
        "requested_mode": mode,
        "checks": checks,
        "missing_requirements": missing,
        "telegram_bot_token_masked": mask_secret(token),
        "telegram_chat_id_present": bool(chat_id),
        "telegram_send_require_production_ready": require_ready,
        "production_ready": production_ready,
        "required_phrase": required_phrase,
        "timestamp_utc": now_utc(),
    }
    if write_output:
        write_json(storage_path / DEFAULT_APPROVAL_FILENAME, result)
    return result


def build_blocked_delivery_result(
    *,
    approval_status: Mapping[str, Any],
    message: str,
    storage_dir: str | Path = "storage",
    message_path: str | Path | None = None,
) -> Dict[str, Any]:
    return {
        "name": "TELEGRAM_DELIVERY",
        "status": "SEND_BLOCKED_BY_APPROVAL_GATE",
        "ok": True,
        "delivery_mode": "send",
        "sent": False,
        "approval_gate_applied": True,
        "approval_status": dict(approval_status),
        "missing_requirements": list(approval_status.get("missing_requirements", [])),
        "message_length": len(message),
        "message_preview": message[:1200],
        "message_path": str(message_path or Path(storage_dir) / "telegram_daily_report_message.txt"),
        "timestamp_utc": now_utc(),
    }
