from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping

from .v5_production_readiness import read_json, run_v5_production_readiness_check, write_json


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def env_bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "y", "on", "enabled"}


def _step(name: str, ok: bool, detail: str, *, priority: str = "required", data: Mapping[str, Any] | None = None) -> dict[str, Any]:
    return {"name": name, "ok": bool(ok), "priority": priority, "detail": detail, "data": dict(data or {})}


def build_v5_production_cutover_checklist(*, data_dir: str | Path = "data", storage_dir: str | Path = "storage", write_output: bool = True) -> dict[str, Any]:
    storage_path = Path(storage_dir)
    data_path = Path(data_dir)
    latest = storage_path / "latest"
    readiness = read_json(latest / "v5_production_readiness_result.json", None)
    if not isinstance(readiness, Mapping):
        readiness = run_v5_production_readiness_check(data_dir=data_path, storage_dir=storage_path, write_output=True)
    old_cutover = read_json(latest / "production_cutover_checklist.json", {})
    daily_operation = read_json(latest / "daily_operation_result.json", {})
    telegram_delivery = read_json(latest / "telegram_delivery_latest.json", {})

    live_trading_enabled = env_bool("LIVE_TRADING_ENABLED", False) or env_bool("ENABLE_REAL_ORDERS", False)
    live_adapter_enabled = env_bool("LIVE_ADAPTER_ENABLED", False) or env_bool("ENABLE_LIVE_ADAPTERS", False)
    telegram_send_mode = str(os.getenv("TELEGRAM_DELIVERY_MODE", "dry_run")).lower()

    checks = [
        _step("v5_production_readiness_ready", bool(readiness.get("ready")), f"v5_readiness_status={readiness.get('status')}"),
        _step("approved_live_strategy_exists", not any(c.get("name") == "approved_live_strategy_version" and not c.get("ok") for c in readiness.get("checks", [])), "Strategy registry must contain approved_live strategy version."),
        _step("hot_cold_path_ready", bool(readiness.get("ready")), "EventBus and StoreWriterWorker must be healthy."),
        _step("parallel_gate_ready", not any(c.get("name") == "parallel_gate_health" and not c.get("ok") for c in readiness.get("checks", [])), "Parallel Gate Runner must pass health probe."),
        _step("shadow_lifecycle_ready", not any(c.get("name") == "shadow_lifecycle_health" and not c.get("ok") for c in readiness.get("checks", [])), "Shadow lifecycle must reconcile."),
        _step("standx_auth_policy_ready", not any(c.get("name") == "standx_auth_health" and not c.get("ok") for c in readiness.get("checks", [])), "StandX auth must fail-closed or be healthy for enabled mode."),
        _step("feedback_report_available", not any(c.get("name") == "feedback_report_health" and not c.get("ok") for c in readiness.get("checks", [])), "Feedback report should exist before production cutover.", priority="recommended"),
        _step("live_trading_still_disabled", not live_trading_enabled, "Live trading must remain disabled until operator limited-live cutover."),
        _step("live_adapters_still_disabled", not live_adapter_enabled, "Live adapters must remain disabled in Step178 package."),
        _step("telegram_send_not_required", telegram_send_mode != "send" or bool(old_cutover.get("ready")), f"telegram_mode={telegram_send_mode}", priority="recommended"),
        _step("daily_operation_optional", isinstance(daily_operation, Mapping) and bool(daily_operation), "Existing daily operation result present if Step167 runner was executed.", priority="info"),
        _step("telegram_dry_run_optional", isinstance(telegram_delivery, Mapping) and bool(telegram_delivery), "Telegram delivery dry-run result present if Step167 runner was executed.", priority="info"),
    ]
    required_failures = [c for c in checks if c.get("priority") == "required" and not c.get("ok")]
    recommended_warnings = [c for c in checks if c.get("priority") == "recommended" and not c.get("ok")]
    ready = not required_failures
    status = "READY_FOR_V5_CUTOVER" if ready else "NOT_READY"
    if ready and recommended_warnings:
        status = "READY_WITH_WARNINGS"
    result = {
        "name": "STEP178_V5_PRODUCTION_CUTOVER_CHECKLIST",
        "status": status,
        "ready": ready,
        "checks": checks,
        "required_failures": required_failures,
        "recommended_warnings": recommended_warnings,
        "manual_next_actions": manual_next_actions(status),
        "live_order_executed": False,
        "auto_live_apply": False,
        "timestamp_utc": utc_now_iso(),
    }
    if write_output:
        write_json(latest / "v5_production_cutover_checklist.json", result)
    return result


def manual_next_actions(status: str) -> list[str]:
    if status == "NOT_READY":
        return [
            "Keep LIVE_TRADING_ENABLED=false and ENABLE_LIVE_ADAPTERS=false.",
            "Review storage/latest/v5_production_readiness_result.json.",
            "Fix required failures before any limited-live cutover.",
            "Continue paper/shadow validation only.",
        ]
    return [
        "Review v5 production readiness and cutover files manually.",
        "Confirm approved_live strategy version is intentional; no auto live apply is allowed.",
        "Run controlled paper/shadow daily operation before limited live.",
        "Only then prepare a separate limited-live approval step.",
    ]
