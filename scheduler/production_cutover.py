from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional

from notify.telegram_send_approval import build_telegram_send_approval_status

DEFAULT_CUTOVER_FILENAME = "latest/production_cutover_checklist.json"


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


def _status_ok(payload: Any, allowed: set[str]) -> bool:
    return isinstance(payload, Mapping) and str(payload.get("status", "")).upper() in allowed


def _step(name: str, ok: bool, detail: str, *, priority: str = "required") -> Dict[str, Any]:
    return {
        "name": name,
        "ok": bool(ok),
        "priority": priority,
        "detail": detail,
    }


def build_production_cutover_checklist(
    *,
    storage_dir: str | Path = "storage",
    target: Optional[str] = None,
    write_output: bool = True,
) -> Dict[str, Any]:
    """Build a manual cutover checklist before enabling send/scheduler/live operations."""
    storage_path = Path(storage_dir)
    latest = storage_path / "latest"
    resolved_target = (target or env_str("PRODUCTION_CUTOVER_TARGET", "telegram_send")).strip().lower()

    readiness = read_json(latest / "production_readiness_result.json", {})
    delivery = read_json(latest / "telegram_delivery_latest.json", {})
    scheduler_health = read_json(latest / "scheduler_health_result.json", {})
    daily_operation = read_json(latest / "daily_operation_result.json", {})
    approval = build_telegram_send_approval_status(storage_dir=storage_path, requested_mode="send", write_output=True)

    telegram_mode = env_str("TELEGRAM_DELIVERY_MODE", "dry_run").lower()
    scheduler_enabled = env_bool("SCHEDULER_ENABLED", False)
    live_trading_enabled = env_bool("LIVE_TRADING_ENABLED", False) or env_bool("ENABLE_REAL_ORDERS", False)
    network_enabled = env_bool("ADDITIONAL_DATA_NETWORK_ENABLED", False) or env_bool("RUN_NETWORK_TESTS", False)

    checks: List[Dict[str, Any]] = [
        _step(
            "production_readiness_ready",
            _status_ok(readiness, {"READY"}),
            f"production_readiness_status={readiness.get('status') if isinstance(readiness, Mapping) else 'missing'}",
        ),
        _step(
            "daily_operation_ok",
            _status_ok(daily_operation, {"OK", "OK_WITH_WARNINGS"}),
            f"daily_operation_status={daily_operation.get('status') if isinstance(daily_operation, Mapping) else 'missing'}",
        ),
        _step(
            "telegram_dry_run_completed",
            isinstance(delivery, Mapping) and delivery.get("delivery_mode") == "dry_run" and delivery.get("status") in {"DRY_RUN_READY", "DISABLED"},
            f"telegram_delivery_mode={delivery.get('delivery_mode') if isinstance(delivery, Mapping) else 'missing'} status={delivery.get('status') if isinstance(delivery, Mapping) else 'missing'}",
        ),
        _step(
            "telegram_send_approval_ready",
            bool(approval.get("approved")),
            f"approval_status={approval.get('status')} missing={','.join(approval.get('missing_requirements', []))}",
        ),
        _step(
            "scheduler_health_healthy",
            _status_ok(scheduler_health, {"HEALTHY"}),
            f"scheduler_health_status={scheduler_health.get('status') if isinstance(scheduler_health, Mapping) else 'missing'}",
        ),
        _step(
            "live_trading_still_disabled",
            not live_trading_enabled,
            "Live trading and real orders must stay disabled during Step167 cutover.",
        ),
        _step(
            "network_mode_checked",
            network_enabled or env_bool("PRODUCTION_CUTOVER_ALLOW_LOCAL_MODE", True),
            f"network_enabled={network_enabled}",
            priority="recommended",
        ),
    ]

    if resolved_target in {"scheduler", "daily_scheduler", "production_scheduler"}:
        checks.append(
            _step(
                "scheduler_enabled_for_cutover",
                scheduler_enabled,
                "SCHEDULER_ENABLED must be true only after Telegram dry-run and readiness checks pass.",
            )
        )
    else:
        checks.append(
            _step(
                "scheduler_not_required_for_telegram_send",
                True,
                f"target={resolved_target}; scheduler cutover not required.",
                priority="info",
            )
        )

    required_failures = [item for item in checks if item.get("priority") == "required" and not item.get("ok")]
    recommended_failures = [item for item in checks if item.get("priority") == "recommended" and not item.get("ok")]
    ready = not required_failures
    status = "READY_FOR_CUTOVER" if ready else "NOT_READY"
    if ready and recommended_failures:
        status = "READY_WITH_WARNINGS"

    result = {
        "name": "STEP167_PRODUCTION_CUTOVER_CHECKLIST",
        "target": resolved_target,
        "status": status,
        "ready": ready,
        "checks": checks,
        "required_failures": required_failures,
        "recommended_warnings": recommended_failures,
        "manual_next_actions": build_manual_next_actions(status=status, target=resolved_target),
        "telegram_delivery_mode": telegram_mode,
        "scheduler_enabled": scheduler_enabled,
        "live_trading_enabled": live_trading_enabled,
        "timestamp_utc": now_utc(),
    }
    if write_output:
        write_json(storage_path / DEFAULT_CUTOVER_FILENAME, result)
    return result


def build_manual_next_actions(*, status: str, target: str) -> List[str]:
    if status == "NOT_READY":
        return [
            "Keep TELEGRAM_DELIVERY_MODE=dry_run.",
            "Review storage/latest/production_cutover_checklist.json.",
            "Fix required_failures before enabling Telegram send or scheduler cutover.",
        ]
    actions = [
        "Review the latest Telegram dry-run preview manually.",
        "Confirm TELEGRAM_SEND_APPROVED=true and TELEGRAM_SEND_APPROVAL_PHRASE match the required phrase.",
        "Switch TELEGRAM_DELIVERY_MODE=send only for a controlled manual test.",
        "Run python run_step167_production_cutover_check.py after the send test.",
    ]
    if target in {"scheduler", "daily_scheduler", "production_scheduler"}:
        actions.extend([
            "Enable SCHEDULER_ENABLED=true only after one successful Telegram send test.",
            "Install the OS-level scheduler separately using the generated scheduler plan.",
        ])
    return actions
