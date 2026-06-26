from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, Mapping, Optional


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def env_str(name: str, default: str = "") -> str:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    return raw.strip()


def env_bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "y", "on", "enabled"}


def write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8")


def build_scheduler_plan(
    *,
    project_root: str | Path = ".",
    command: Optional[str] = None,
    daily_time: Optional[str] = None,
    timezone: Optional[str] = None,
    enabled: Optional[bool] = None,
) -> Dict[str, Any]:
    root = Path(project_root).resolve()
    resolved_command = command or env_str("SCHEDULER_COMMAND", "python run_step165_daily_operation.py")
    resolved_time = daily_time or env_str("SCHEDULER_DAILY_TIME", "09:00")
    resolved_timezone = timezone or env_str("SCHEDULER_TIMEZONE", env_str("REPORT_TIMEZONE", "Asia/Seoul"))
    resolved_enabled = env_bool("SCHEDULER_ENABLED", False) if enabled is None else bool(enabled)
    return {
        "name": "CRYPTO_AI_SYSTEM_DAILY_OPERATION",
        "enabled": resolved_enabled,
        "cadence": "daily",
        "daily_time": resolved_time,
        "timezone": resolved_timezone,
        "project_root": str(root),
        "command": resolved_command,
        "working_directory": str(root),
        "safe_default": "scheduler_plan_only_until_user_installs_os_task",
        "windows_task_hint": f"schtasks /Create /SC DAILY /TN CryptoAISystemDaily /TR \"cd /d {root} && {resolved_command}\" /ST {resolved_time}",
        "created_at": now_utc(),
    }


def write_scheduler_plan(
    *,
    storage_dir: str | Path = "storage",
    project_root: str | Path = ".",
    command: Optional[str] = None,
    daily_time: Optional[str] = None,
    timezone: Optional[str] = None,
    enabled: Optional[bool] = None,
) -> Dict[str, Any]:
    storage_path = Path(storage_dir)
    plan = build_scheduler_plan(
        project_root=project_root,
        command=command,
        daily_time=daily_time,
        timezone=timezone,
        enabled=enabled,
    )
    write_json(storage_path / "latest" / "scheduler_plan.json", plan)
    return plan


def build_scheduler_health(
    *,
    storage_dir: str | Path = "storage",
    required_outputs: Optional[Mapping[str, str | Path]] = None,
    operation_result: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    storage_path = Path(storage_dir)
    default_required = {
        "research_signal": storage_path / "latest" / "research_signal.json",
        "trading_cycle": storage_path / "latest" / "trading_cycle_result.json",
        "permission_audit_latest": storage_path / "latest" / "permission_gate_audit_latest.json",
        "paper_risk_level_report": storage_path / "latest" / "paper_risk_level_report.json",
        "telegram_message": storage_path / "telegram_daily_report_message.txt",
        "telegram_delivery": storage_path / "latest" / "telegram_delivery_latest.json",
        "daily_operation": storage_path / "latest" / "daily_operation_result.json",
    }
    required = dict(required_outputs or default_required)
    missing = [name for name, path in required.items() if not Path(path).exists()]
    step_failures = []
    if operation_result:
        for step in operation_result.get("steps", []):
            if isinstance(step, Mapping) and step.get("ok") is False:
                step_failures.append(step.get("name", "unknown"))
    status = "HEALTHY" if not missing and not step_failures else "UNHEALTHY"
    result = {
        "name": "SCHEDULER_HEALTH_STEP165",
        "status": status,
        "missing_outputs": missing,
        "step_failures": step_failures,
        "required_outputs": {name: str(path) for name, path in required.items()},
        "operation_status": operation_result.get("status") if operation_result else None,
        "timestamp_utc": now_utc(),
    }
    write_json(storage_path / "latest" / "scheduler_health_result.json", result)
    return result
