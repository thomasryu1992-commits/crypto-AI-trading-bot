from __future__ import annotations

import json
from pathlib import Path

from crypto_ai_system.events.event_envelope import EventEnvelope
from crypto_ai_system.events.local_jsonl_event_bus import LocalJsonlEventBus
from crypto_ai_system.runtime.hot_path_order_service import HotPathOrderService
from crypto_ai_system.stores.decision_store import DECISION_TYPES, DecisionStore
from crypto_ai_system.stores.execution_store import ExecutionStore
from crypto_ai_system.stores.market_snapshot_store import MarketSnapshotStore
from crypto_ai_system.stores.missed_trade_store import MissedTradeStore
from crypto_ai_system.stores.outcome_store import OutcomeStore
from crypto_ai_system.stores.signal_store import SignalStore
from crypto_ai_system.workers.store_writer_worker import StoreWriterWorker


def entry_candidate(**overrides):
    base = {
        "candidate_id": "cand_step176",
        "strategy_id": "LONG_MAIN",
        "strategy_version": "v1.0.0",
        "side": "LONG",
        "canonical_symbol": "BTC-PERP",
        "execution_symbol": "BTC-USD",
        "timeframe": "1h",
        "entry_price": 100000,
        "quantity": 0.01,
        "stop_loss": 99400,
        "take_profit": 101800,
        "rr": 3.0,
        "mode": "paper",
        "data_source": "hyperliquid_market",
    }
    base.update(overrides)
    return base


def research_signal(**overrides):
    base = {
        "signal_id": "rs_step176",
        "direction_bias": "long",
        "market_condition": "neutral",
        "allow_long": True,
        "allow_short": False,
        "trade_permission": {
            "allow_long": True,
            "allow_short": False,
            "allow_new_position": True,
            "risk_level": "normal",
        },
        "preferred_venue": "hyperliquid",
        "venue_rank": ["hyperliquid", "extended", "standx"],
    }
    base.update(overrides)
    return base


def venue_snapshots():
    return [
        {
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
            "funding_rate": 0.0001,
        }
    ]


def test_step176_store_classes_normalize_core_event_types(tmp_path: Path) -> None:
    event = EventEnvelope(
        event_type="signal.entry_candidate",
        payload={"entry_candidate": entry_candidate(), "research_signal_id": "rs_1", "mode": "paper"},
        correlation_id="corr176",
    ).to_dict()
    result = SignalStore(tmp_path).append_event(event)
    assert result.written is True
    row = SignalStore(tmp_path).read_all()[0]
    assert row["strategy_id"] == "LONG_MAIN"
    assert row["side"] == "LONG"

    decision = EventEnvelope(event_type="decision.production_entry_gate", payload={"order_intent_allowed": False, "block_reasons": ["SPREAD_TOO_WIDE"]}).to_dict()
    dres = DecisionStore(tmp_path).append_event(decision)
    assert dres.written is True
    assert DecisionStore(tmp_path).read_all()[0]["decision_type"] == "BLOCKED_BY_LIQUIDITY"

    exec_event = EventEnvelope(event_type="execution.paper_route_result", payload={"order_intent": {"order_intent_id": "oi1"}, "route_result": {"status": "ROUTED_TO_PAPER_ADAPTER", "selected_venue": "hyperliquid", "live_order_executed": False}}).to_dict()
    assert ExecutionStore(tmp_path).append_event(exec_event).written is True
    assert ExecutionStore(tmp_path).read_all()[0]["venue"] == "hyperliquid"

    missed = EventEnvelope(event_type="missed_trade.blocked_candidate", payload={"entry_candidate": entry_candidate(), "gate_decision": {"status": "BLOCKED", "block_reasons": ["DATA_STALE"]}}).to_dict()
    assert MissedTradeStore(tmp_path).append_event(missed).written is True
    assert MissedTradeStore(tmp_path).read_all()[0]["strategy_id"] == "LONG_MAIN"

    outcome = EventEnvelope(event_type="outcome.trade_result", payload={"order_intent_id": "oi1", "net_r": 1.5, "mfe": 2.1, "mae": -0.4}).to_dict()
    assert OutcomeStore(tmp_path).append_event(outcome).written is True
    assert OutcomeStore(tmp_path).read_all()[0]["net_r"] == 1.5


def test_step176_worker_routes_hot_path_events_to_live_learning_stores(tmp_path: Path) -> None:
    event_path = tmp_path / "events.jsonl"
    service = HotPathOrderService(event_bus=LocalJsonlEventBus(path=event_path))
    hot = service.process_entry_candidate(
        entry_candidate=entry_candidate(),
        research_signal=research_signal(),
        venue_snapshots=venue_snapshots(),
        risk_state={"max_daily_loss_hit": False},
        execution_state={"kill_switch_active": False, "duplicate_candle_order": False},
        mode="paper",
    )
    assert hot["status"] == "HOT_PATH_COMPLETED"
    result = StoreWriterWorker(event_path=event_path, store_dir=tmp_path / "stores").consume_all().to_dict()
    assert result["status"] == "CONSUMED"
    assert result["written_events"] >= 4
    assert (tmp_path / "stores" / "market_snapshot_store.jsonl").exists()
    assert (tmp_path / "stores" / "signal_store.jsonl").exists()
    assert (tmp_path / "stores" / "decision_store.jsonl").exists()
    assert (tmp_path / "stores" / "execution_store.jsonl").exists()


def test_step176_decision_type_standard_contains_required_values() -> None:
    required = {
        "EXECUTED",
        "BLOCKED_BY_DATA",
        "BLOCKED_BY_RESEARCH_SIGNAL",
        "BLOCKED_BY_LIQUIDITY",
        "BLOCKED_BY_VENUE_DISAGREEMENT",
        "BLOCKED_BY_RISK",
        "REDUCED_SIZE",
        "SKIPPED_DUPLICATE_SIGNAL",
        "SKIPPED_OPEN_POSITION",
        "EXECUTION_FAILED",
    }
    assert required.issubset(DECISION_TYPES)


def test_step176_hot_path_still_has_no_direct_store_write(tmp_path: Path) -> None:
    event_path = tmp_path / "events.jsonl"
    service = HotPathOrderService(event_bus=LocalJsonlEventBus(path=event_path))
    hot = service.process_entry_candidate(
        entry_candidate=entry_candidate(),
        research_signal=research_signal(),
        venue_snapshots=venue_snapshots(),
        mode="paper",
    )
    assert hot["direct_store_write_performed"] is False
    assert hot["direct_report_write_performed"] is False
    assert not (tmp_path / "stores").exists()
