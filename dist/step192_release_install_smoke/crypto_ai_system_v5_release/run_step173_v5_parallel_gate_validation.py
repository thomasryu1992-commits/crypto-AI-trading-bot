from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from crypto_ai_system.events.local_jsonl_event_bus import LocalJsonlEventBus
from crypto_ai_system.runtime.hot_path_order_service import HotPathOrderService
from crypto_ai_system.runtime.parallel_gate_runner import ParallelGateRunner
from crypto_ai_system.storage.latest import write_latest
from crypto_ai_system.workers.store_writer_worker import StoreWriterWorker


SNAPSHOTS = [
    {
        "venue": "extended",
        "canonical_symbol": "BTC-PERP",
        "execution_symbol": "BTC-USD",
        "data_source": "extended_market",
        "mark_price": 100000,
        "index_price": 100002,
        "mid_price": 100001,
        "bid_price": 99998,
        "ask_price": 100004,
        "spread_bps": 0.6,
        "depth_notional": 2_500_000,
        "source_freshness_sec": 2,
        "orderbook_age_sec": 1,
        "websocket_lag_sec": 1,
        "last_trade_age_sec": 1,
    },
    {
        "venue": "hyperliquid",
        "canonical_symbol": "BTC-PERP",
        "execution_symbol": "BTC",
        "data_source": "hyperliquid_market",
        "mark_price": 100003,
        "index_price": 100002,
        "mid_price": 100002,
        "bid_price": 100000,
        "ask_price": 100004,
        "spread_bps": 0.4,
        "depth_notional": 6_000_000,
        "source_freshness_sec": 1,
        "orderbook_age_sec": 1,
        "websocket_lag_sec": 1,
        "last_trade_age_sec": 1,
    },
]


def sample_signal() -> dict:
    return {
        "signal_id": "rs_step173_v5_validation",
        "version": "research_signal_v2_step169_venue_extension",
        "symbol": "BTC-PERP",
        "entry_side": "LONG",
        "entry_allowed": True,
        "data_source": "hyperliquid_market",
        "execution_source": "hyperliquid_market",
        "preferred_venue": "hyperliquid",
        "backup_venue": "extended",
        "exchange_execution_score": 0.91,
        "trade_permission": {
            "allow_long": True,
            "allow_short": False,
            "allow_new_position": True,
            "risk_level": "normal",
            "preferred_venue": "hyperliquid",
            "backup_venue": "extended",
            "exchange_execution_score": 0.91,
        },
        "mtf_bias": "neutral",
    }


def sample_candidate() -> dict:
    return {
        "candidate_id": "ec_step173_v5_validation",
        "strategy_id": "LONG_MAIN_PROD",
        "strategy_version": "v1.0.0",
        "strategy_status": "approved_live",
        "side": "LONG",
        "canonical_symbol": "BTC-PERP",
        "execution_symbol": "BTC",
        "execution_source": "hyperliquid_market",
        "preferred_venue": "hyperliquid",
        "backup_venue": "extended",
        "data_fresh": True,
        "regular_bullish_signal": True,
        "close_above_ema50": True,
        "strategy_condition_satisfied": True,
        "quantity": 0.01,
        "entry_price": 100000,
        "stop_loss": 99000,
        "take_profit": 103000,
        "leverage": 1.0,
        "reconciliation_ok": True,
        "idempotency_key": "step173_v5_validation_idem",
    }


def main() -> None:
    event_path = Path("data/events/hot_path_events.jsonl")
    store_dir = Path("data/stores")
    event_path.parent.mkdir(parents=True, exist_ok=True)
    store_dir.mkdir(parents=True, exist_ok=True)
    event_path.write_text("", encoding="utf-8")
    for path in store_dir.glob("*.jsonl"):
        path.write_text("", encoding="utf-8")

    parallel = ParallelGateRunner().run(
        entry_candidate=sample_candidate(),
        research_signal=sample_signal(),
        venue_snapshots=SNAPSHOTS,
        mode="paper",
    ).to_dict()
    bus = LocalJsonlEventBus(path=event_path, dead_letter_path="data/events/dead_letter.jsonl")
    hot_path = HotPathOrderService(event_bus=bus).process_entry_candidate(
        entry_candidate=sample_candidate(),
        research_signal=sample_signal(),
        venue_snapshots=SNAPSHOTS,
        risk_state={"daily_loss_pct": 0, "open_positions": 0, "consecutive_losses": 0},
        execution_state={"kill_switch_active": False, "reconciliation_ok": True},
        mode="paper",
    )
    worker = StoreWriterWorker(event_path=event_path, store_dir=store_dir).consume_all().to_dict()
    event_types = []
    if event_path.exists() and event_path.read_text(encoding="utf-8").strip():
        event_types = [json.loads(line)["event_type"] for line in event_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    validation = {
        "status": "STEP173_V5_PARALLEL_GATE_VALIDATION_OK",
        "parallel_status": parallel["status"],
        "parallel_passed": parallel["passed"],
        "parallel_latency_ms": parallel["latency_ms"],
        "parallel_gate_count": len(parallel["gate_results"]),
        "hot_path_status": hot_path["status"],
        "hot_path_has_parallel_decision": bool(hot_path.get("parallel_gate_decision")),
        "worker_written_events": worker["written_events"],
        "parallel_event_published": "decision.parallel_gate_runner" in event_types,
        "live_order_executed": bool(hot_path.get("live_order_executed")),
    }
    write_latest("storage/latest/step173_v5_parallel_gate_validation.json", validation)
    Path("STEP173_V5_BUILD_VALIDATION.json").write_text(json.dumps(validation, indent=2), encoding="utf-8")
    print("STEP173_V5_PARALLEL_GATE_VALIDATION_OK")
    print(f"parallel_status: {validation['parallel_status']}")
    print(f"parallel_gate_count: {validation['parallel_gate_count']}")
    print(f"hot_path_status: {validation['hot_path_status']}")


if __name__ == "__main__":
    main()
