from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping

from crypto_ai_system.auth.auth_health_monitor import evaluate_standx_auth_health
from crypto_ai_system.events.local_jsonl_event_bus import LocalJsonlEventBus
from crypto_ai_system.feedback.strategy_version_registry import StrategyVersionRegistry
from crypto_ai_system.runtime.parallel_gate_runner import ParallelGateRunner
from crypto_ai_system.workers.store_writer_worker import StoreWriterWorker


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def read_json(path: str | Path, default: Any = None) -> Any:
    p = Path(path)
    if not p.exists():
        return default
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return default


def write_json(path: str | Path, payload: Mapping[str, Any]) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(dict(payload), ensure_ascii=False, indent=2, default=str, sort_keys=True), encoding="utf-8")


@dataclass(frozen=True)
class V5ReadinessCheck:
    name: str
    ok: bool
    status: str
    priority: str = "required"
    detail: str = ""
    data: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _sample_candidate() -> dict[str, Any]:
    return {
        "candidate_id": "step178_candidate",
        "strategy_id": "LONG_MAIN",
        "strategy_version": "v1.0.0",
        "side": "LONG",
        "canonical_symbol": "BTC-PERP",
        "source_type": "extended_live",
        "execution_source": "extended_live",
        "data_source": "extended_live",
        "data_fresh": True,
        "timeframe": "1h",
        "entry_price": 100000.0,
        "stop_loss": 99400.0,
        "take_profit": 101800.0,
        "rr": 3.0,
        "quantity": 0.001,
        "mode": "paper",
        "preferred_venue": "hyperliquid",
    }


def _sample_signal() -> dict[str, Any]:
    return {
        "signal_id": "step178_research_signal",
        "entry_side": "LONG",
        "entry_allowed": True,
        "trade_permission": {"allow_long": True, "allow_short": False, "allow_new_position": True, "risk_level": "normal", "preferred_venue": "hyperliquid", "backup_venue": "extended"},
        "allow_long": True,
        "allow_short": False,
        "allow_new_position": True,
        "risk_level": "normal",
        "entry_allowed": True,
        "execution_source": "extended_live",
        "data_source": "extended_live",
        "data_fresh": True,
        "preferred_venue": "hyperliquid",
        "backup_venue": "extended",
        "venue_rank": ["hyperliquid", "extended", "standx"],
        "venue_execution_allowed": True,
        "block_reasons": [],
    }


def _sample_venue_snapshots() -> list[dict[str, Any]]:
    return [
        {
            "venue": "hyperliquid",
            "canonical_symbol": "BTC-PERP",
            "execution_symbol": "BTC",
            "source_type": "hyperliquid_live",
            "mid_price": 100000.0,
            "mark_price": 100000.0,
            "index_price": 99995.0,
            "bid_price": 99999.0,
            "ask_price": 100001.0,
            "spread_bps": 0.2,
            "depth_notional": 2_000_000,
            "orderbook_age_sec": 2,
            "websocket_lag_sec": 1,
            "last_trade_age_sec": 2,
            "venue_live_allowed": False,
            "healthy": True,
        },
        {
            "venue": "extended",
            "canonical_symbol": "BTC-PERP",
            "execution_symbol": "BTC-USD",
            "source_type": "extended_live",
            "mid_price": 100010.0,
            "mark_price": 100010.0,
            "index_price": 99998.0,
            "bid_price": 100008.0,
            "ask_price": 100012.0,
            "spread_bps": 0.4,
            "depth_notional": 1_000_000,
            "orderbook_age_sec": 3,
            "websocket_lag_sec": 1,
            "last_trade_age_sec": 2,
            "venue_live_allowed": False,
            "healthy": True,
        },
    ]


def _check_strategy_registry(feedback_dir: Path) -> V5ReadinessCheck:
    registry = StrategyVersionRegistry(feedback_dir / "strategy_version_registry.json")
    records = registry.load()
    approved = [r for r in records if r.get("status") == "approved_live" and r.get("approved_live")]
    ok = bool(approved)
    return V5ReadinessCheck(
        name="approved_live_strategy_version",
        ok=ok,
        status="OK" if ok else "BLOCKED",
        detail="At least one approved_live strategy version is required before v5 production cutover.",
        data={"approved_count": len(approved), "record_count": len(records), "approved_versions": approved[:5]},
    )


def _check_event_bus(event_path: Path, dead_letter_path: Path) -> V5ReadinessCheck:
    health = LocalJsonlEventBus(path=event_path, dead_letter_path=dead_letter_path).health_check().to_dict()
    return V5ReadinessCheck(
        name="event_bus_health",
        ok=bool(health.get("ok")),
        status="OK" if health.get("ok") else "BLOCKED",
        detail="EventBus must be writable so Hot Path can publish and return quickly.",
        data=health,
    )


def _check_store_writer(event_path: Path, store_dir: Path, dead_letter_path: Path) -> V5ReadinessCheck:
    worker = StoreWriterWorker(event_path=event_path, store_dir=store_dir, dead_letter_path=dead_letter_path)
    result = worker.consume_all().to_dict()
    ok = result.get("status") in {"CONSUMED", "NO_EVENTS"} and int(result.get("failed_events") or 0) == 0
    return V5ReadinessCheck(
        name="cold_path_store_writer_worker",
        ok=ok,
        status="OK" if ok else "BLOCKED",
        detail="StoreWriterWorker must consume events without failed writes.",
        data=result,
    )


def _check_parallel_gate() -> V5ReadinessCheck:
    decision = ParallelGateRunner().run(
        entry_candidate=_sample_candidate(),
        research_signal=_sample_signal(),
        venue_snapshots=_sample_venue_snapshots(),
        mode="paper",
    ).to_dict()
    ok = bool(decision.get("passed")) and decision.get("status") == "PARALLEL_GATES_PASSED"
    return V5ReadinessCheck(
        name="parallel_gate_health",
        ok=ok,
        status="OK" if ok else "BLOCKED",
        detail="Parallel gates must pass with required latency and fail-closed semantics available.",
        data={"status": decision.get("status"), "latency_ms": decision.get("latency_ms"), "gate_count": len(decision.get("gate_results") or []), "block_reasons": decision.get("block_reasons")},
    )


def _check_shadow_lifecycle(latest_dir: Path) -> V5ReadinessCheck:
    payload = read_json(latest_dir / "step174_shadow_execution_result.json", {})
    ok = isinstance(payload, Mapping) and payload.get("status") == "SHADOW_RECONCILED" and payload.get("live_order_executed") is False
    # If the latest file is absent, run a local shadow check with no network sends.
    if not ok:
        from crypto_ai_system.execution.shadow_execution_engine import ShadowExecutionEngine
        order_intent = {
            "order_intent_id": "step178_shadow_probe",
            "side": "BUY",
            "canonical_symbol": "BTC-PERP",
            "venue": "hyperliquid",
            "quantity": 0.001,
            "entry_price": 100000.0,
            "live_order_requested": False,
            "live_order_executed": False,
        }
        payload = ShadowExecutionEngine(venue_snapshots=_sample_venue_snapshots()).execute(order_intent, mode="shadow").to_dict()
        write_json(latest_dir / "step178_shadow_lifecycle_probe.json", payload)
        ok = payload.get("status") == "SHADOW_RECONCILED" and payload.get("live_order_executed") is False
    return V5ReadinessCheck(
        name="shadow_lifecycle_health",
        ok=ok,
        status="OK" if ok else "BLOCKED",
        detail="Shadow lifecycle must reconcile without network send or live execution.",
        data={"status": payload.get("status"), "lifecycle_state": (payload.get("lifecycle") or {}).get("state"), "live_order_executed": payload.get("live_order_executed")},
    )


def _check_standx_auth(mode: str = "paper") -> V5ReadinessCheck:
    snapshot = {"venue": "standx", "requires_standx_auth_daemon": False}
    health = evaluate_standx_auth_health(snapshot, cfg={"enabled": False}, mode=mode).to_dict()
    ok = bool(health.get("healthy"))
    return V5ReadinessCheck(
        name="standx_auth_health",
        ok=ok,
        status="OK" if ok else "BLOCKED",
        detail="StandX auth must be externalized from adapter; paper mode may not require token.",
        data=health,
    )


def _check_feedback_report(feedback_dir: Path) -> V5ReadinessCheck:
    report_path = feedback_dir / "daily_strategy_feedback_report.md"
    dry_path = feedback_dir / "telegram_feedback_dry_run.json"
    report_exists = report_path.exists() and report_path.stat().st_size > 0
    dry = read_json(dry_path, {})
    dry_ok = isinstance(dry, Mapping) and dry.get("sent") is False
    return V5ReadinessCheck(
        name="feedback_report_health",
        ok=report_exists and dry_ok,
        status="OK" if report_exists and dry_ok else "WARN",
        priority="recommended",
        detail="Daily feedback report and Telegram feedback dry-run should exist before production cutover.",
        data={"report_exists": report_exists, "telegram_feedback_dry_run_sent": dry.get("sent") if isinstance(dry, Mapping) else None},
    )


def build_v5_health_snapshot(*, data_dir: str | Path = "data", storage_dir: str | Path = "storage") -> dict[str, Any]:
    data_path = Path(data_dir)
    storage_path = Path(storage_dir)
    event_path = data_path / "events" / "hot_path_events.jsonl"
    dead_letter_path = data_path / "events" / "dead_letter.jsonl"
    latest_dir = storage_path / "latest"
    feedback_dir = data_path / "feedback"
    store_dir = data_path / "stores"
    latest_dir.mkdir(parents=True, exist_ok=True)

    checks = [
        _check_strategy_registry(feedback_dir),
        _check_event_bus(event_path, dead_letter_path),
        _check_store_writer(event_path, store_dir, dead_letter_path),
        _check_parallel_gate(),
        _check_shadow_lifecycle(latest_dir),
        _check_standx_auth(mode="paper"),
        _check_feedback_report(feedback_dir),
    ]
    required_failures = [c.to_dict() for c in checks if c.priority == "required" and not c.ok]
    recommended_warnings = [c.to_dict() for c in checks if c.priority == "recommended" and not c.ok]
    status = "READY" if not required_failures else "NOT_READY"
    if status == "READY" and recommended_warnings:
        status = "READY_WITH_WARNINGS"
    return {
        "name": "STEP178_V5_PRODUCTION_OPERATION_READINESS",
        "status": status,
        "ready": not required_failures,
        "checks": [c.to_dict() for c in checks],
        "required_failures": required_failures,
        "recommended_warnings": recommended_warnings,
        "live_order_executed": False,
        "auto_live_apply": False,
        "timestamp_utc": utc_now_iso(),
    }


def run_v5_production_readiness_check(*, data_dir: str | Path = "data", storage_dir: str | Path = "storage", write_output: bool = True) -> dict[str, Any]:
    result = build_v5_health_snapshot(data_dir=data_dir, storage_dir=storage_dir)
    if write_output:
        write_json(Path(storage_dir) / "latest" / "v5_production_readiness_result.json", result)
    return result
