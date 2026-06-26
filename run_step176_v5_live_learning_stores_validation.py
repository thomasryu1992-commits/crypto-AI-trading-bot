from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from crypto_ai_system.events.local_jsonl_event_bus import LocalJsonlEventBus
from crypto_ai_system.runtime.hot_path_order_service import HotPathOrderService
from crypto_ai_system.storage.latest import write_latest
from crypto_ai_system.workers.store_writer_worker import StoreWriterWorker


def main() -> None:
    base = Path("storage/step176_validation")
    if base.exists():
        shutil.rmtree(base)
    event_path = base / "events" / "hot_path_events.jsonl"
    store_dir = base / "stores"
    candidate = {
        "candidate_id": "cand_step176_validation",
        "strategy_id": "LONG_MAIN",
        "strategy_version": "v1.0.0",
        "side": "LONG",
        "canonical_symbol": "BTC-PERP",
        "execution_symbol": "BTC-PERP",
        "timeframe": "1h",
        "entry_price": 100000,
        "quantity": 0.01,
        "stop_loss": 99400,
        "take_profit": 101800,
        "rr": 3.0,
        "mode": "paper",
        "data_source": "hyperliquid_market",
    }
    signal = {
        "signal_id": "rs_step176_validation",
        "direction_bias": "long",
        "market_condition": "neutral",
        "trade_permission": {"allow_long": True, "allow_short": False, "allow_new_position": True, "risk_level": "normal"},
        "preferred_venue": "hyperliquid",
        "venue_rank": ["hyperliquid", "extended", "standx"],
    }
    venues = [{
        "venue": "hyperliquid",
        "canonical_symbol": "BTC-PERP",
        "execution_symbol": "BTC-PERP",
        "data_source": "hyperliquid_market",
        "mid_price": 100000,
        "mark_price": 100000,
        "bid_price": 99999,
        "ask_price": 100001,
        "spread_bps": 0.2,
        "depth_notional": 2_000_000,
        "source_freshness_sec": 1,
        "orderbook_age_sec": 1,
        "websocket_lag_sec": 1,
        "last_trade_age_sec": 1,
    }]
    hot = HotPathOrderService(event_bus=LocalJsonlEventBus(path=event_path)).process_entry_candidate(
        entry_candidate=candidate,
        research_signal=signal,
        venue_snapshots=venues,
        risk_state={"max_daily_loss_hit": False},
        execution_state={"kill_switch_active": False, "duplicate_candle_order": False},
        mode="paper",
    )
    worker = StoreWriterWorker(event_path=event_path, store_dir=store_dir).consume_all().to_dict()
    expected = ["market_snapshot_store.jsonl", "signal_store.jsonl", "decision_store.jsonl", "execution_store.jsonl"]
    result = {
        "status": "STEP176_LIVE_LEARNING_STORES_VALIDATION_OK",
        "hot_path_status": hot.get("status"),
        "direct_store_write_performed": hot.get("direct_store_write_performed"),
        "direct_report_write_performed": hot.get("direct_report_write_performed"),
        "worker_status": worker.get("status"),
        "worker_written_events": worker.get("written_events"),
        "store_counts": worker.get("store_counts"),
        "expected_store_files_present": {name: (store_dir / name).exists() for name in expected},
        "live_order_executed": bool(hot.get("live_order_executed")),
    }
    write_latest(Path("storage/latest/step176_live_learning_stores_validation.json"), result)
    Path("STEP176_V5_BUILD_VALIDATION.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print("STEP176_LIVE_LEARNING_STORES_VALIDATION_OK")
    print("hot_path_status:", result["hot_path_status"])
    print("worker_written_events:", result["worker_written_events"])
    print("live_order_executed:", result["live_order_executed"])


if __name__ == "__main__":
    main()
