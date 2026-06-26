from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Tuple


DEFAULT_RESULT_FILENAME = "latest/production_readiness_result.json"
DEFAULT_ALERT_FILENAME = "latest/scheduler_failure_alert_payload.json"


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def env_bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "y", "on", "enabled"}


def env_int(name: str, default: int = 0) -> int:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        return int(float(raw))
    except Exception:
        return default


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


def parse_timestamp(value: Any) -> Optional[datetime]:
    if not value:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if not isinstance(value, str):
        return None
    candidate = value.strip()
    if not candidate:
        return None
    if candidate.endswith("Z"):
        candidate = candidate[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(candidate)
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def age_minutes(timestamp: Optional[datetime]) -> Optional[float]:
    if timestamp is None:
        return None
    return max(0.0, (datetime.now(timezone.utc) - timestamp.astimezone(timezone.utc)).total_seconds() / 60.0)


def _file_status(path: Path, *, max_age_minutes: int) -> Dict[str, Any]:
    exists = path.exists()
    result: Dict[str, Any] = {"path": str(path), "exists": exists}
    if not exists:
        result["status"] = "missing"
        return result
    result["size_bytes"] = path.stat().st_size
    modified_at = datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc)
    result["modified_at_utc"] = modified_at.isoformat()
    result["age_minutes"] = round(age_minutes(modified_at) or 0.0, 2)
    result["status"] = "ok" if result["age_minutes"] <= max_age_minutes else "stale"
    return result


def check_required_outputs(
    *,
    storage_dir: str | Path = "storage",
    max_age_minutes: Optional[int] = None,
) -> Dict[str, Any]:
    """Check whether the core daily-operation outputs exist and are fresh enough."""
    storage_path = Path(storage_dir)
    latest = storage_path / "latest"
    resolved_max_age = max_age_minutes or env_int("PRODUCTION_MAX_OUTPUT_AGE_MINUTES", 180)
    required = {
        "research_signal": latest / "research_signal.json",
        "trading_cycle": latest / "trading_cycle_result.json",
        "permission_audit_latest": latest / "permission_gate_audit_latest.json",
        "paper_risk_level_report": latest / "paper_risk_level_report.json",
        "telegram_message": storage_path / "telegram_daily_report_message.txt",
        "telegram_delivery": latest / "telegram_delivery_latest.json",
        "scheduler_health": latest / "scheduler_health_result.json",
        "daily_operation": latest / "daily_operation_result.json",
    }
    files = {name: _file_status(path, max_age_minutes=resolved_max_age) for name, path in required.items()}
    missing = [name for name, item in files.items() if item["status"] == "missing"]
    stale = [name for name, item in files.items() if item["status"] == "stale"]
    return {
        "name": "REQUIRED_OUTPUT_CHECK",
        "status": "OK" if not missing and not stale else "WARN",
        "max_age_minutes": resolved_max_age,
        "missing_outputs": missing,
        "stale_outputs": stale,
        "files": files,
    }


def check_telegram_message_quality(
    *,
    storage_dir: str | Path = "storage",
    message_filename: str = "telegram_daily_report_message.txt",
    min_length: Optional[int] = None,
) -> Dict[str, Any]:
    storage_path = Path(storage_dir)
    message_path = storage_path / message_filename
    minimum = min_length or env_int("TELEGRAM_MIN_MESSAGE_LENGTH", 80)
    message = message_path.read_text(encoding="utf-8", errors="replace") if message_path.exists() else ""
    required_phrases = [
        phrase.strip()
        for phrase in env_str(
            "TELEGRAM_REQUIRED_PHRASES",
            "Crypto,Trade Permission,Risk Level",
        ).split(",")
        if phrase.strip()
    ]
    missing_phrases = [phrase for phrase in required_phrases if phrase.lower() not in message.lower()]
    issues: List[str] = []
    if not message_path.exists():
        issues.append("message_file_missing")
    if len(message.strip()) < minimum:
        issues.append("message_too_short")
    if missing_phrases:
        issues.append("required_phrases_missing")
    lowered_message = message.lower()
    placeholder_hit = any(token.lower() in lowered_message for token in ["{{", "}}", "<todo", "todo:"])
    # Treat NaN as a placeholder only when it appears as a standalone token.
    placeholder_hit = placeholder_hit or any(token in {"nan", "none", "null"} for token in lowered_message.replace("|", " ").replace(",", " ").split())
    if placeholder_hit:
        issues.append("message_contains_placeholder_values")
    return {
        "name": "TELEGRAM_MESSAGE_QUALITY_CHECK",
        "status": "OK" if not issues else "WARN",
        "path": str(message_path),
        "length": len(message),
        "min_length": minimum,
        "required_phrases": required_phrases,
        "missing_phrases": missing_phrases,
        "issues": issues,
        "preview": message[:700],
    }


def check_operation_failures(operation_result: Optional[Mapping[str, Any]]) -> Dict[str, Any]:
    step_failures: List[str] = []
    required_failures: List[str] = []
    if operation_result:
        for step in operation_result.get("steps", []):
            if not isinstance(step, Mapping):
                continue
            if step.get("ok") is False:
                name = str(step.get("name", "unknown"))
                step_failures.append(name)
                if step.get("required", True):
                    required_failures.append(name)
    operation_status = operation_result.get("status") if operation_result else "UNKNOWN"
    return {
        "name": "OPERATION_FAILURE_CHECK",
        "status": "OK" if not required_failures and operation_status in {"OK", "OK_WITH_WARNINGS"} else "WARN",
        "operation_status": operation_status,
        "step_failures": step_failures,
        "required_failures": required_failures,
    }


def build_recovery_plan(
    *,
    output_check: Mapping[str, Any],
    message_quality: Mapping[str, Any],
    operation_check: Mapping[str, Any],
    scheduler_health: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    actions: List[Dict[str, Any]] = []
    if output_check.get("missing_outputs"):
        actions.append({
            "priority": "high",
            "type": "rerun_daily_operation",
            "reason": "required_outputs_missing",
            "command": "python run_step166_daily_operation_production_check.py",
        })
    if output_check.get("stale_outputs"):
        actions.append({
            "priority": "medium",
            "type": "refresh_stale_outputs",
            "reason": "required_outputs_stale",
            "command": "python run_step165_daily_operation.py",
        })
    if message_quality.get("status") != "OK":
        actions.append({
            "priority": "medium",
            "type": "review_telegram_message",
            "reason": ",".join(message_quality.get("issues", [])) or "telegram_quality_warning",
            "command": "python run_step164_permission_telegram_validation.py",
        })
    if operation_check.get("required_failures"):
        actions.append({
            "priority": "high",
            "type": "inspect_failed_steps",
            "reason": ",".join(operation_check.get("required_failures", [])),
            "command": "python run_step166_production_readiness_validation.py",
        })
    if scheduler_health and scheduler_health.get("status") not in {None, "HEALTHY"}:
        actions.append({
            "priority": "high",
            "type": "inspect_scheduler_health",
            "reason": "scheduler_unhealthy",
            "command": "python run_step165_scheduler_validation.py",
        })
    return {
        "name": "DAILY_OPERATION_RECOVERY_PLAN",
        "status": "NO_ACTION_REQUIRED" if not actions else "ACTION_REQUIRED",
        "actions": actions,
    }


def build_failure_alert_payload(
    *,
    readiness: Mapping[str, Any],
    storage_dir: str | Path = "storage",
) -> Dict[str, Any]:
    status = readiness.get("status")
    alert_required = status in {"FAILED", "WARN"}
    recovery_actions = readiness.get("recovery_plan", {}).get("actions", [])
    text_lines = [
        "[Crypto AI System Production Readiness]",
        f"Status: {status}",
        f"Generated: {readiness.get('timestamp_utc')}",
    ]
    if recovery_actions:
        text_lines.append("Recovery actions:")
        for idx, action in enumerate(recovery_actions, start=1):
            text_lines.append(f"{idx}. {action.get('type')} - {action.get('reason')}")
    else:
        text_lines.append("No recovery action required.")
    return {
        "name": "SCHEDULER_FAILURE_ALERT_PAYLOAD",
        "alert_required": alert_required,
        "delivery_mode": env_str("SCHEDULER_FAILURE_ALERT_MODE", "dry_run"),
        "telegram_enabled": env_bool("TELEGRAM_ENABLED", False),
        "message": "\n".join(text_lines),
        "storage_dir": str(Path(storage_dir)),
        "timestamp_utc": now_utc(),
    }


def run_production_readiness_check(
    *,
    storage_dir: str | Path = "storage",
    operation_result: Optional[Mapping[str, Any]] = None,
    write_outputs: bool = True,
) -> Dict[str, Any]:
    storage_path = Path(storage_dir)
    latest = storage_path / "latest"
    latest.mkdir(parents=True, exist_ok=True)
    if operation_result is None:
        loaded = read_json(latest / "daily_operation_result.json", {})
        operation_result = loaded if isinstance(loaded, Mapping) else {}
    scheduler_health = read_json(latest / "scheduler_health_result.json", {})
    if not isinstance(scheduler_health, Mapping):
        scheduler_health = {}

    output_check = check_required_outputs(storage_dir=storage_path)
    message_quality = check_telegram_message_quality(storage_dir=storage_path)
    operation_check = check_operation_failures(operation_result)
    recovery_plan = build_recovery_plan(
        output_check=output_check,
        message_quality=message_quality,
        operation_check=operation_check,
        scheduler_health=scheduler_health,
    )
    hard_fail = bool(output_check.get("missing_outputs")) or bool(operation_check.get("required_failures"))
    warn = (
        bool(output_check.get("stale_outputs"))
        or message_quality.get("status") != "OK"
        or scheduler_health.get("status") not in {None, "HEALTHY"}
        or operation_check.get("status") != "OK"
    )
    status = "FAILED" if hard_fail else "WARN" if warn else "READY"
    result = {
        "name": "STEP166_PRODUCTION_READINESS_CHECK",
        "status": status,
        "ok": status == "READY",
        "output_check": output_check,
        "telegram_message_quality": message_quality,
        "operation_check": operation_check,
        "scheduler_health_status": scheduler_health.get("status"),
        "recovery_plan": recovery_plan,
        "timestamp_utc": now_utc(),
    }
    alert = build_failure_alert_payload(readiness=result, storage_dir=storage_path)
    result["failure_alert_payload"] = alert
    if write_outputs:
        write_json(storage_path / DEFAULT_RESULT_FILENAME, result)
        write_json(storage_path / DEFAULT_ALERT_FILENAME, alert)
    return result
