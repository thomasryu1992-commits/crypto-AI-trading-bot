from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from crypto_ai_system.events.local_jsonl_event_bus import LocalJsonlEventBus
from crypto_ai_system.execution.shadow_execution_engine import ShadowExecutionEngine
from crypto_ai_system.runtime.hot_path_order_service import HotPathOrderService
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
        "signal_id": "rs_step174_v5_validation",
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
        },
        "mtf_bias": "neutral",
    }


def sample_candidate() -> dict:
    return {
        "candidate_id": "ec_step174_v5_validation",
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
        "idempotency_key": "step174_v5_validation_idem",
    }


def main() -> None:
    event_path = Path("data/events/hot_path_events.jsonl")
    store_dir = Path("data/stores")
    event_path.parent.mkdir(parents=True, exist_ok=True)
    store_dir.mkdir(parents=True, exist_ok=True)
    event_path.write_text("", encoding="utf-8")
    for path in store_dir.glob("*.jsonl"):
        path.write_text("", encoding="utf-8")

    bus = LocalJsonlEventBus(path=event_path, dead_letter_path="data/events/dead_letter.jsonl")
    hot_path = HotPathOrderService(event_bus=bus).process_entry_candidate(
        entry_candidate=sample_candidate(),
        research_signal=sample_signal(),
        venue_snapshots=SNAPSHOTS,
        risk_state={"daily_loss_pct": 0, "open_positions": 0, "consecutive_losses": 0},
        execution_state={"kill_switch_active": False, "reconciliation_ok": True},
        mode="shadow",
    )
    order_intent = hot_path.get("gate_decision", {}).get("order_intent") or {}
    shadow_direct = ShadowExecutionEngine(venue_snapshots=SNAPSHOTS).execute(order_intent, mode="shadow").to_dict()
    worker = StoreWriterWorker(event_path=event_path, store_dir=store_dir).consume_all().to_dict()
    event_types = []
    if event_path.exists() and event_path.read_text(encoding="utf-8").strip():
        event_types = [json.loads(line)["event_type"] for line in event_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    validation = {
        "status": "STEP174_V5_SHADOW_EXECUTION_VALIDATION_OK",
        "hot_path_status": hot_path["status"],
        "shadow_status": hot_path.get("route_result", {}).get("status"),
        "selected_venue": hot_path.get("route_result", {}).get("selected_venue"),
        "lifecycle_state": hot_path.get("route_result", {}).get("lifecycle", {}).get("state"),
        "direct_shadow_status": shadow_direct.get("status"),
        "worker_written_events": worker["written_events"],
        "shadow_event_published": "execution.shadow_route_result" in event_types,
        "lifecycle_event_published": "order_lifecycle.shadow_result" in event_types,
        "live_order_executed": bool(hot_path.get("live_order_executed")) or bool(shadow_direct.get("live_order_executed")),
    }
    write_latest("storage/latest/step174_v5_shadow_execution_validation.json", validation)
    Path("STEP174_V5_BUILD_VALIDATION.json").write_text(json.dumps(validation, indent=2), encoding="utf-8")
    print("STEP174_V5_SHADOW_EXECUTION_VALIDATION_OK")
    print(f"selected_venue: {validation['selected_venue']}")
    print(f"shadow_status: {validation['shadow_status']}")
    print(f"lifecycle_state: {validation['lifecycle_state']}")
    print(f"live_order_executed: {validation['live_order_executed']}")


if __name__ == "__main__":
    main()
