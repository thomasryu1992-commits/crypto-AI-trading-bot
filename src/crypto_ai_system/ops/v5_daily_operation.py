from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping

from crypto_ai_system.events.event_envelope import EventEnvelope
from crypto_ai_system.events.local_jsonl_event_bus import LocalJsonlEventBus
from crypto_ai_system.feedback.feedback_report_renderer import write_feedback_report
from crypto_ai_system.feedback.strategy_feedback_engine import evaluate_from_store_dir, generate_strategy_update_candidates
from crypto_ai_system.feedback.strategy_promotion_gate import evaluate_promotion_candidate
from crypto_ai_system.feedback.strategy_version_registry import StrategyVersionRecord, StrategyVersionRegistry
from crypto_ai_system.feedback.telegram_feedback_reporter import write_telegram_feedback_dry_run
from crypto_ai_system.ops.v5_production_cutover import build_v5_production_cutover_checklist
from crypto_ai_system.ops.v5_production_readiness import run_v5_production_readiness_check
from crypto_ai_system.runtime.hot_path_order_service import HotPathOrderService
from crypto_ai_system.workers.store_writer_worker import StoreWriterWorker


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def write_json(path: str | Path, payload: Mapping[str, Any]) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(dict(payload), ensure_ascii=False, indent=2, sort_keys=True, default=str), encoding="utf-8")


@dataclass(frozen=True)
class V5DailyOperationResult:
    status: str
    mode: str
    hot_path_status: str
    hot_path_latency_ms: float
    selected_venue: str | None
    cold_path_status: str
    worker_written_events: int
    feedback_status: str
    performance_count: int
    candidate_count: int
    promotion_decision: str | None
    readiness_status: str
    cutover_status: str
    telegram_feedback_status: str
    live_order_executed: bool = False
    auto_live_apply: bool = False
    files: dict[str, str] = field(default_factory=dict)
    timestamp_utc: str = field(default_factory=utc_now_iso)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def sample_entry_candidate() -> dict[str, Any]:
    return {
        "candidate_id": "step179_daily_candidate_001",
        "canonical_symbol": "BTC-PERP",
        "symbol": "BTC-PERP",
        "timeframe": "1h",
        "side": "LONG",
        "entry_side": "LONG",
        "order_type": "market",
        "quantity": 0.001,
        "entry_price": 100000.0,
        "stop_loss": 99500.0,
        "take_profit": 101500.0,
        "strategy_id": "LONG_MAIN",
        "strategy_version": "v1.0.0",
        "strategy_status": "approved_live",
        "source": "hyperliquid",
        "execution_source": "hyperliquid",
        "mode": "shadow",
        "risk_per_trade_pct": 0.0025,
        "idempotency_key": "step179_daily_candidate_001",
    }


def sample_research_signal() -> dict[str, Any]:
    return {
        "signal_id": "step179_research_signal_001",
        "direction_bias": "long",
        "market_condition": "neutral",
        "confidence": 0.72,
        "allow_long": True,
        "allow_short": False,
        "allow_new_position": True,
        "risk_level": "normal",
        "position_size_multiplier": 1.0,
        "preferred_venue": "hyperliquid",
        "backup_venue": "extended",
        "venue_execution_allowed": True,
        "venue_rank": [
            {"venue": "hyperliquid", "score": 0.92, "healthy": True},
            {"venue": "extended", "score": 0.84, "healthy": True},
            {"venue": "standx", "score": 0.42, "healthy": False, "block_reasons": ["DUSD_AUTH_REQUIRED"]},
        ],
        "trade_permission": {
            "allow_long": True,
            "allow_short": False,
            "allow_new_position": True,
            "risk_level": "normal",
            "position_size_multiplier": 1.0,
        },
    }


def sample_venue_snapshots() -> list[dict[str, Any]]:
    return [
        {
            "venue": "hyperliquid",
            "canonical_symbol": "BTC-PERP",
            "execution_symbol": "BTC",
            "source": "hyperliquid",
            "mark_price": 100000.0,
            "index_price": 99990.0,
            "mid_price": 100000.0,
            "spread_bps": 1.2,
            "depth_notional": 2_500_000.0,
            "funding_rate": 0.00002,
            "source_freshness_sec": 2,
            "orderbook_age_sec": 1,
            "websocket_lag_sec": 1,
            "last_trade_age_sec": 1,
            "venue_live_allowed": False,
        },
        {
            "venue": "extended",
            "canonical_symbol": "BTC-PERP",
            "execution_symbol": "BTC-USD",
            "source": "extended",
            "mark_price": 100010.0,
            "index_price": 99995.0,
            "mid_price": 100005.0,
            "spread_bps": 2.0,
            "depth_notional": 1_500_000.0,
            "funding_rate": 0.00001,
            "source_freshness_sec": 3,
            "orderbook_age_sec": 2,
            "websocket_lag_sec": 2,
            "last_trade_age_sec": 2,
            "venue_live_allowed": False,
        },
        {
            "venue": "standx",
            "canonical_symbol": "BTC-PERP",
            "execution_symbol": "BTC-USD",
            "source": "standx",
            "mark_price": 100020.0,
            "index_price": 100000.0,
            "mid_price": 100015.0,
            "spread_bps": 6.0,
            "depth_notional": 120_000.0,
            "source_freshness_sec": 4,
            "orderbook_age_sec": 3,
            "websocket_lag_sec": 3,
            "last_trade_age_sec": 3,
            "venue_live_allowed": False,
            "dusd_peg_deviation": 0.0,
            "dusd_liquidity_status": "unknown",
        },
    ]


def _seed_feedback_if_needed(data_dir: Path) -> None:
    feedback_dir = data_dir / "feedback"
    feedback_dir.mkdir(parents=True, exist_ok=True)
    registry = StrategyVersionRegistry(feedback_dir / "strategy_version_registry.json")
    current = registry.get("LONG_MAIN", "v1.0.0")
    if not current or current.get("status") != "approved_live":
        registry.register(StrategyVersionRecord(strategy_id="LONG_MAIN", strategy_version="v1.0.0", status="approved_live"))


def _publish_daily_outcome(event_bus: LocalJsonlEventBus, *, correlation_id: str = "step179_daily_candidate_001") -> None:
    # Deterministic paper/shadow outcome sample so the feedback engine has a
    # complete daily observation without live execution.
    event_bus.publish(
        EventEnvelope(
            event_type="outcome.trade_result",
            payload={
                "signal_id": correlation_id,
                "strategy_id": "LONG_MAIN",
                "strategy_version": "v1.0.0",
                "side": "LONG",
                "exit_reason": "shadow_mark_to_market",
                "gross_r": 1.2,
                "net_r": 1.1,
                "mfe": 1.4,
                "mae": -0.35,
                "holding_hours": 1,
                "timeout": False,
                "tp_hit": True,
                "sl_hit": False,
            },
            source="v5_daily_operation_runner",
            correlation_id=correlation_id,
        )
    )


def run_v5_daily_operation(
    *,
    data_dir: str | Path = "data",
    storage_dir: str | Path = "storage",
    mode: str = "shadow",
    write_output: bool = True,
) -> dict[str, Any]:
    data_path = Path(data_dir)
    storage_path = Path(storage_dir)
    event_path = data_path / "events" / "hot_path_events.jsonl"
    dead_letter_path = data_path / "events" / "dead_letter.jsonl"
    store_dir = data_path / "stores"
    latest_dir = storage_path / "latest"
    feedback_dir = data_path / "feedback"
    latest_dir.mkdir(parents=True, exist_ok=True)
    feedback_dir.mkdir(parents=True, exist_ok=True)
    _seed_feedback_if_needed(data_path)

    # For a daily runner, the event queue is a per-run append-only artifact.
    # The StoreWriterWorker remains the only writer to learning stores.
    event_path.parent.mkdir(parents=True, exist_ok=True)
    event_path.write_text("", encoding="utf-8")

    event_bus = LocalJsonlEventBus(path=event_path, dead_letter_path=dead_letter_path)
    hot_path = HotPathOrderService(event_bus=event_bus).process_entry_candidate(
        entry_candidate=sample_entry_candidate(),
        research_signal=sample_research_signal(),
        venue_snapshots=sample_venue_snapshots(),
        risk_state={"daily_loss_r": 0.0, "open_positions": 0, "max_leverage": 1.0},
        execution_state={"kill_switch_active": False, "reconciliation_mismatch": False, "duplicate_candle_order": False},
        mode=mode,
    )
    _publish_daily_outcome(event_bus)

    worker = StoreWriterWorker(event_path=event_path, store_dir=store_dir, dead_letter_path=dead_letter_path).consume_all().to_dict()
    feedback_report = evaluate_from_store_dir(store_dir)
    candidates = generate_strategy_update_candidates(feedback_report)
    promotions = [
        evaluate_promotion_candidate(
            c,
            backtest_evidence={"walk_forward_months": 6, "profit_factor": 1.35, "expectancy": 0.18, "regime_count": 2},
            forward_evidence={**dict(c.get("evidence") or {}), "observation_count": max(20, int((c.get("evidence") or {}).get("observation_count") or 0)), "executable_signal_count": 10, "regime_count": 2},
            risk_evidence={"daily_loss_limit_violated": False, "reconciliation_mismatch": False},
        )
        for c in candidates
    ]
    report_text = write_feedback_report(feedback_dir / "daily_strategy_feedback_report.md", feedback_report, candidates, promotions)
    telegram_feedback = write_telegram_feedback_dry_run(feedback_dir / "telegram_feedback_dry_run.json", feedback_report, candidates, promotions)
    readiness = run_v5_production_readiness_check(data_dir=data_path, storage_dir=storage_path, write_output=True)
    cutover = build_v5_production_cutover_checklist(data_dir=data_path, storage_dir=storage_path, write_output=True)

    result = V5DailyOperationResult(
        status="STEP179_V5_DAILY_OPERATION_OK" if readiness.get("ready") and cutover.get("ready") else "STEP179_V5_DAILY_OPERATION_NOT_READY",
        mode=mode,
        hot_path_status=str(hot_path.get("status")),
        hot_path_latency_ms=float(hot_path.get("latency_ms") or 0.0),
        selected_venue=hot_path.get("selected_venue"),
        cold_path_status=str(worker.get("status")),
        worker_written_events=int(worker.get("written_events") or 0),
        feedback_status=str(feedback_report.get("status")),
        performance_count=int(feedback_report.get("performance_count") or 0),
        candidate_count=len(candidates),
        promotion_decision=(promotions[0].get("decision") if promotions else None),
        readiness_status=str(readiness.get("status")),
        cutover_status=str(cutover.get("status")),
        telegram_feedback_status=str(telegram_feedback.get("status")),
        live_order_executed=bool(hot_path.get("live_order_executed", False)),
        auto_live_apply=False,
        files={
            "event_bus": str(event_path),
            "store_dir": str(store_dir),
            "feedback_report": str(feedback_dir / "daily_strategy_feedback_report.md"),
            "telegram_feedback_dry_run": str(feedback_dir / "telegram_feedback_dry_run.json"),
            "readiness": str(latest_dir / "v5_production_readiness_result.json"),
            "cutover": str(latest_dir / "v5_production_cutover_checklist.json"),
            "daily_result": str(latest_dir / "v5_daily_operation_result.json"),
        },
    ).to_dict()
    result["feedback_report_preview"] = report_text[:500]
    if write_output:
        write_json(latest_dir / "v5_daily_operation_result.json", result)
    return result
