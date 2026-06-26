from __future__ import annotations

import json
import traceback
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Mapping, Optional

from core.json_io import atomic_write_json, read_json
from notify.telegram_dry_run import deliver_daily_telegram_report
from notify.telegram_summary_builder import build_and_save_daily_telegram_message
from scheduler.daily_scheduler import build_scheduler_health, write_scheduler_plan
from scheduler.production_readiness import run_production_readiness_check


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def _step(name: str, fn: Callable[[], Any], *, required: bool = True) -> Dict[str, Any]:
    started_at = now_utc()
    try:
        output = fn()
        return {
            "name": name,
            "ok": True,
            "required": required,
            "started_at": started_at,
            "finished_at": now_utc(),
            "summary": summarize_step_output(output),
        }
    except Exception as exc:
        return {
            "name": name,
            "ok": False,
            "required": required,
            "started_at": started_at,
            "finished_at": now_utc(),
            "error_type": exc.__class__.__name__,
            "error": str(exc),
            "traceback_tail": traceback.format_exc().splitlines()[-12:],
        }


def summarize_step_output(output: Any) -> Dict[str, Any]:
    if isinstance(output, Mapping):
        summary: Dict[str, Any] = {}
        for key in (
            "status",
            "ok",
            "source",
            "signal",
            "paper_status",
            "delivery_mode",
            "message_length",
            "risk_level",
            "entry_side",
            "entry_allowed",
        ):
            if key in output:
                summary[key] = output.get(key)
        if "research_signal" in output and isinstance(output.get("research_signal"), Mapping):
            rs = output["research_signal"]
            summary["research_signal_id"] = rs.get("signal_id")
            summary["entry_side"] = rs.get("entry_side")
            summary["entry_allowed"] = rs.get("entry_allowed")
        if "trading_signal" in output and isinstance(output.get("trading_signal"), Mapping):
            ts = output["trading_signal"]
            summary["signal"] = ts.get("signal")
            summary["risk_level"] = ts.get("risk_level")
        if "paper_result" in output and isinstance(output.get("paper_result"), Mapping):
            summary["paper_status"] = output["paper_result"].get("status")
        if "feature_frames" in output:
            summary["feature_frames"] = output.get("feature_frames")
        return summary or {"type": "dict", "keys": list(output.keys())[:20]}
    return {"type": type(output).__name__, "repr": repr(output)[:300]}


def ensure_market_snapshot_from_research(storage_dir: str | Path = "storage") -> Dict[str, Any]:
    storage_path = Path(storage_dir)
    latest = storage_path / "latest"
    research_snapshot = read_json(latest / "research_snapshot.json", {})
    research_signal = read_json(latest / "research_signal.json", {})
    signal_snapshot = research_signal.get("snapshot", {}) if isinstance(research_signal, dict) else {}
    source = research_snapshot if isinstance(research_snapshot, dict) and research_snapshot else signal_snapshot
    if not isinstance(source, dict) or not source:
        raise RuntimeError("No research snapshot available to build market_snapshot.json")
    last_close = source.get("last_close") or source.get("close") or source.get("current_price")
    snapshot = {
        "created_at": now_utc(),
        "symbol": source.get("symbol") or research_signal.get("symbol") or "BTC-PERP",
        "timeframe": source.get("timeframe") or "PT1H",
        "source_type": source.get("data_source") or source.get("source") or research_signal.get("data_source") or "unknown",
        "data_quality": "research_signal_snapshot",
        "is_synthetic": bool(source.get("is_synthetic", False)),
        "is_fallback": bool(source.get("is_fallback", False)),
        "last_candle_time": source.get("timestamp") or source.get("last_candle_time"),
        "last_close": float(last_close) if last_close is not None else None,
        "close": float(last_close) if last_close is not None else None,
        "trend_bias": source.get("trend_bias") or source.get("mtf_bias") or "neutral",
        "market_condition": source.get("market_condition"),
        "research_signal_id": research_signal.get("signal_id"),
        "entry_side": research_signal.get("entry_side"),
        "entry_allowed": research_signal.get("entry_allowed"),
        "trading_allowed_by_data_source": research_signal.get("trading_allowed_by_data_source"),
        "data_block_reasons": research_signal.get("block_reasons", []),
    }
    atomic_write_json(latest / "market_snapshot.json", snapshot)
    return snapshot


def run_daily_operation_flow(
    *,
    project_root: str | Path = ".",
    telegram_mode: Optional[str] = None,
    storage_dir: str | Path = "storage",
) -> Dict[str, Any]:
    root = Path(project_root).resolve()
    storage_path = root / storage_dir if not Path(storage_dir).is_absolute() else Path(storage_dir)
    latest = storage_path / "latest"
    latest.mkdir(parents=True, exist_ok=True)
    steps = []

    def run_research() -> Dict[str, Any]:
        from crypto_ai_system.config import load_config
        from crypto_ai_system.research.raw_score_pipeline import run_raw_to_score_pipeline
        cfg = load_config(root)
        return run_raw_to_score_pipeline(cfg)

    def run_trading() -> Dict[str, Any]:
        from trading.trading_cycle import run_trading_cycle
        return run_trading_cycle()

    steps.append(_step("research_feature_signal_pipeline", run_research, required=True))
    steps.append(_step("market_snapshot_bridge", lambda: ensure_market_snapshot_from_research(storage_path), required=True))
    steps.append(_step("trading_permission_cycle", run_trading, required=True))
    steps.append(_step("telegram_message_build", lambda: build_and_save_daily_telegram_message(storage_dir=storage_path), required=True))
    steps.append(_step("telegram_delivery", lambda: deliver_daily_telegram_report(storage_dir=storage_path, mode=telegram_mode), required=True))
    scheduler_plan = write_scheduler_plan(storage_dir=storage_path, project_root=root)
    # Write provisional result before scheduler health checks for required output presence.
    result = {
        "name": "STEP165_DAILY_OPERATION_FLOW",
        "status": "PENDING_HEALTH_CHECK",
        "started_at": steps[0]["started_at"] if steps else now_utc(),
        "finished_at": now_utc(),
        "project_root": str(root),
        "storage_dir": str(storage_path),
        "steps": steps,
        "scheduler_plan": scheduler_plan,
    }
    atomic_write_json(latest / "daily_operation_result.json", result)
    scheduler_health = build_scheduler_health(storage_dir=storage_path, operation_result=result)
    hard_failures = [s for s in steps if s.get("required") and not s.get("ok")]
    result["scheduler_health"] = scheduler_health
    preliminary_status = "OK" if not hard_failures and scheduler_health.get("status") == "HEALTHY" else "FAILED"
    result["status"] = preliminary_status
    result["finished_at"] = now_utc()
    atomic_write_json(latest / "daily_operation_result.json", result)

    production_readiness = run_production_readiness_check(storage_dir=storage_path, operation_result=result)
    result["production_readiness"] = {
        "status": production_readiness.get("status"),
        "ok": production_readiness.get("ok"),
        "recovery_plan_status": production_readiness.get("recovery_plan", {}).get("status"),
        "alert_required": production_readiness.get("failure_alert_payload", {}).get("alert_required"),
    }
    if preliminary_status == "OK" and production_readiness.get("status") == "WARN":
        result["status"] = "OK_WITH_WARNINGS"
    elif production_readiness.get("status") == "FAILED":
        result["status"] = "FAILED"
    result["finished_at"] = now_utc()
    atomic_write_json(latest / "daily_operation_result.json", result)
    return result
