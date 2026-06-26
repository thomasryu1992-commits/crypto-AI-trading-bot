from __future__ import annotations

import json
from pathlib import Path

from crypto_ai_system.events.local_jsonl_event_bus import LocalJsonlEventBus
from crypto_ai_system.execution.order_lifecycle import OrderLifecycle
from crypto_ai_system.execution.shadow_execution_engine import ShadowExecutionEngine
from crypto_ai_system.execution.venue_reconciliation import VenueReconciliation
from crypto_ai_system.runtime.hot_path_order_service import HotPathOrderService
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


def signal() -> dict:
    return {
        "signal_id": "rs_test_step174_v5",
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


def candidate() -> dict:
    return {
        "candidate_id": "ec_test_step174_v5",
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
        "idempotency_key": "test_step174_v5_idem",
    }


def order_intent() -> dict:
    return {
        "order_intent_id": "oi_test_step174_v5",
        "created_at": "2026-06-25T00:00:00+00:00",
        "status": "CREATED",
        "mode": "shadow",
        "venue": "hyperliquid",
        "backup_venue": "extended",
        "canonical_symbol": "BTC-PERP",
        "execution_symbol": "BTC",
        "side": "LONG",
        "order_type": "market",
        "quantity": 0.01,
        "entry_price": 100000,
        "stop_loss": 99000,
        "take_profit": 103000,
        "risk_level": "normal",
        "position_size_multiplier": 1.0,
        "strategy_id": "LONG_MAIN_PROD",
        "strategy_version": "v1.0.0",
        "research_signal_id": "rs_test_step174_v5",
        "idempotency_key": "test_step174_v5_idem",
    }


def test_step174_lifecycle_valid_transition_sequence() -> None:
    lifecycle = OrderLifecycle(order_intent_id="oi_lifecycle", venue="hyperliquid", mode="shadow")
    lifecycle.transition("VALIDATED").transition("ROUTED").transition("SHADOW_SENT").transition("ACKED_SIMULATED").transition("FILLED").transition("RECONCILED")
    data = lifecycle.to_dict()
    assert data["state"] == "RECONCILED"
    assert data["terminal"] is True
    assert [x["to_state"] for x in data["transitions"]] == ["VALIDATED", "ROUTED", "SHADOW_SENT", "ACKED_SIMULATED", "FILLED", "RECONCILED"]


def test_step174_shadow_execution_engine_reconciles_without_live_order() -> None:
    result = ShadowExecutionEngine(venue_snapshots=SNAPSHOTS).execute(order_intent(), mode="shadow").to_dict()
    assert result["status"] == "SHADOW_RECONCILED"
    assert result["selected_venue"] == "hyperliquid"
    assert result["lifecycle"]["state"] == "RECONCILED"
    assert result["adapter_result"]["ack_simulated"] is True
    assert result["adapter_result"]["shadow_payload"]["network_send_performed"] is False
    assert result["live_order_executed"] is False


def test_step174_shadow_reconciliation_blocks_live_execution_detection() -> None:
    reconciliation = VenueReconciliation().reconcile_shadow(order_intent(), {"accepted": True, "ack_simulated": True, "live_order_executed": True}).to_dict()
    assert reconciliation["reconciled"] is False
    assert "LIVE_ORDER_EXECUTION_DETECTED" in reconciliation["block_reasons"]


def test_step174_hot_path_shadow_publishes_shadow_and_lifecycle_events(tmp_path: Path) -> None:
    event_path = tmp_path / "events.jsonl"
    bus = LocalJsonlEventBus(path=event_path, dead_letter_path=tmp_path / "dead.jsonl")
    result = HotPathOrderService(event_bus=bus).process_entry_candidate(
        entry_candidate=candidate(),
        research_signal=signal(),
        venue_snapshots=SNAPSHOTS,
        risk_state={"daily_loss_pct": 0, "open_positions": 0, "consecutive_losses": 0},
        execution_state={"kill_switch_active": False, "reconciliation_ok": True},
        mode="shadow",
    )
    assert result["status"] == "HOT_PATH_COMPLETED"
    assert result["route_result"]["status"] == "SHADOW_RECONCILED"
    assert result["live_order_executed"] is False
    events = [json.loads(x) for x in event_path.read_text(encoding="utf-8").strip().splitlines()]
    event_types = {x["event_type"] for x in events}
    assert "execution.shadow_route_result" in event_types
    assert "order_lifecycle.shadow_result" in event_types
    assert "execution.paper_route_result" not in event_types


def test_step174_cold_path_worker_writes_lifecycle_store(tmp_path: Path) -> None:
    event_path = tmp_path / "events.jsonl"
    store_dir = tmp_path / "stores"
    bus = LocalJsonlEventBus(path=event_path, dead_letter_path=tmp_path / "dead.jsonl")
    HotPathOrderService(event_bus=bus).process_entry_candidate(
        entry_candidate=candidate(),
        research_signal=signal(),
        venue_snapshots=SNAPSHOTS,
        risk_state={"daily_loss_pct": 0, "open_positions": 0, "consecutive_losses": 0},
        execution_state={"kill_switch_active": False, "reconciliation_ok": True},
        mode="shadow",
    )
    worker = StoreWriterWorker(event_path=event_path, store_dir=store_dir, dead_letter_path=tmp_path / "dead.jsonl").consume_all().to_dict()
    assert worker["status"] == "CONSUMED"
    assert worker["store_counts"].get("order_lifecycle_store.jsonl") == 1
    assert (store_dir / "order_lifecycle_store.jsonl").exists()
