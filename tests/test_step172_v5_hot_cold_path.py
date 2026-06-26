from __future__ import annotations

import json
from pathlib import Path

from crypto_ai_system.events.event_envelope import EventEnvelope, REQUIRED_EVENT_FIELDS
from crypto_ai_system.events.local_jsonl_event_bus import LocalJsonlEventBus
from crypto_ai_system.runtime.hot_path_order_service import HOT_PATH_LIVE_BLOCK_REASON, HotPathOrderService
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
        "signal_id": "rs_test_step172_v5",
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
        "candidate_id": "ec_test_step172_v5",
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
        "idempotency_key": "test_step172_v5_idem",
    }


def test_step172_event_envelope_schema() -> None:
    event = EventEnvelope(event_type="signal.entry_candidate", payload={"x": 1}, correlation_id="abc")
    data = event.to_dict()
    assert REQUIRED_EVENT_FIELDS.issubset(data.keys())
    assert data["event_id"]
    assert data["schema_version"] == "event_envelope_v1"


def test_step172_local_jsonl_event_bus_publishes(tmp_path: Path) -> None:
    path = tmp_path / "events.jsonl"
    bus = LocalJsonlEventBus(path=path, dead_letter_path=tmp_path / "dead.jsonl")
    result = bus.publish(EventEnvelope(event_type="decision.production_entry_gate", payload={"ok": True}))
    assert result.ok is True
    rows = path.read_text(encoding="utf-8").strip().splitlines()
    assert len(rows) == 1
    assert json.loads(rows[0])["event_type"] == "decision.production_entry_gate"
    assert bus.health_check().ok is True


def test_step172_hot_path_publishes_events_and_does_not_write_reports(tmp_path: Path) -> None:
    event_path = tmp_path / "hot_path_events.jsonl"
    bus = LocalJsonlEventBus(path=event_path, dead_letter_path=tmp_path / "dead.jsonl")
    service = HotPathOrderService(event_bus=bus)
    result = service.process_entry_candidate(
        entry_candidate=candidate(),
        research_signal=signal(),
        venue_snapshots=SNAPSHOTS,
        risk_state={"daily_loss_pct": 0, "open_positions": 0, "consecutive_losses": 0},
        execution_state={"kill_switch_active": False, "reconciliation_ok": True},
        mode="paper",
    )
    assert result["status"] == "HOT_PATH_COMPLETED"
    assert result["order_intent_allowed"] is True
    assert result["selected_venue"] == "hyperliquid"
    assert result["cold_path_handoff"] is True
    assert result["direct_store_write_performed"] is False
    assert result["direct_report_write_performed"] is False
    assert result["live_order_executed"] is False
    events = [json.loads(x) for x in event_path.read_text(encoding="utf-8").strip().splitlines()]
    event_types = {x["event_type"] for x in events}
    assert "signal.entry_candidate" in event_types
    assert "decision.production_entry_gate" in event_types
    assert "execution.paper_route_result" in event_types


def test_step172_cold_path_worker_consumes_events_into_stores(tmp_path: Path) -> None:
    event_path = tmp_path / "events.jsonl"
    store_dir = tmp_path / "stores"
    bus = LocalJsonlEventBus(path=event_path, dead_letter_path=tmp_path / "dead.jsonl")
    service = HotPathOrderService(event_bus=bus)
    service.process_entry_candidate(
        entry_candidate=candidate(),
        research_signal=signal(),
        venue_snapshots=SNAPSHOTS,
        risk_state={"daily_loss_pct": 0, "open_positions": 0, "consecutive_losses": 0},
        execution_state={"kill_switch_active": False, "reconciliation_ok": True},
        mode="paper",
    )
    worker_result = StoreWriterWorker(event_path=event_path, store_dir=store_dir).consume_all()
    assert worker_result.written_events >= 3
    assert (store_dir / "signal_store.jsonl").exists()
    assert (store_dir / "decision_store.jsonl").exists()
    assert (store_dir / "execution_store.jsonl").exists()


def test_step172_hot_path_blocks_live_mode_and_still_publishes_decision(tmp_path: Path) -> None:
    event_path = tmp_path / "events.jsonl"
    bus = LocalJsonlEventBus(path=event_path, dead_letter_path=tmp_path / "dead.jsonl")
    service = HotPathOrderService(event_bus=bus)
    result = service.process_entry_candidate(
        entry_candidate=candidate(),
        research_signal=signal(),
        venue_snapshots=SNAPSHOTS,
        risk_state={"daily_loss_pct": 0, "open_positions": 0, "consecutive_losses": 0},
        execution_state={"kill_switch_active": False, "reconciliation_ok": True},
        mode="live",
    )
    assert result["status"] == "BLOCKED_BY_HOT_PATH_MODE_POLICY"
    assert HOT_PATH_LIVE_BLOCK_REASON in result["block_reasons"]
    assert result["live_order_executed"] is False
    events = [json.loads(x) for x in event_path.read_text(encoding="utf-8").strip().splitlines()]
    assert {x["event_type"] for x in events} == {"signal.entry_candidate", "decision.hot_path_blocked"}
