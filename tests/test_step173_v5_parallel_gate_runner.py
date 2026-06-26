from __future__ import annotations

import json
import time
from pathlib import Path

from crypto_ai_system.events.local_jsonl_event_bus import LocalJsonlEventBus
from crypto_ai_system.runtime.parallel_gate_runner import ParallelGateRunner
from crypto_ai_system.runtime.gate_timeout_policy import GateTimeoutPolicy
from crypto_ai_system.runtime.hot_path_order_service import HotPathOrderService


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
        "signal_id": "rs_test_step173_v5",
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
        "candidate_id": "ec_test_step173_v5",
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
        "idempotency_key": "test_step173_v5_idem",
    }


def test_step173_parallel_gates_pass_with_latency_metadata() -> None:
    runner = ParallelGateRunner()
    decision = runner.run(entry_candidate=candidate(), research_signal=signal(), venue_snapshots=SNAPSHOTS, mode="paper")
    data = decision.to_dict()
    assert data["status"] == "PARALLEL_GATES_PASSED"
    assert data["passed"] is True
    assert data["latency_ms"] >= 0
    names = {g["name"] for g in data["gate_results"]}
    assert names == {"DataQualityGate", "LiquidityGate", "ResearchSignalGate", "VenueControlGate", "VenueHealthGate"}
    assert all("latency_ms" in g for g in data["gate_results"])


def test_step173_parallel_gate_fail_closed_on_missing_required_input() -> None:
    decision = ParallelGateRunner().run(entry_candidate=None, research_signal=signal(), venue_snapshots=SNAPSHOTS, mode="paper")
    assert decision.passed is False
    assert "ENTRY_CANDIDATE_MISSING" in decision.block_reasons


def test_step173_parallel_gate_fail_closed_on_exception() -> None:
    runner = ParallelGateRunner()

    def boom(*args, **kwargs):
        raise RuntimeError("forced gate error")

    runner.production_entry_gate.data_quality_gate = boom  # type: ignore[method-assign]
    decision = runner.run(entry_candidate=candidate(), research_signal=signal(), venue_snapshots=SNAPSHOTS, mode="paper")
    assert decision.passed is False
    assert "DATAQUALITYGATE_EXCEPTION" in decision.block_reasons
    data_quality = [g for g in decision.gate_results if g["name"] == "DataQualityGate"][0]
    assert data_quality["status"] == "EXCEPTION"


def test_step173_parallel_gate_fail_closed_on_timeout() -> None:
    runner = ParallelGateRunner(timeout_policy=GateTimeoutPolicy(data_quality_gate_ms=1.0, total_hot_path_budget_ms=300.0))

    def slow(*args, **kwargs):
        time.sleep(0.05)
        return runner.production_entry_gate.liquidity_gate(SNAPSHOTS, "hyperliquid")

    runner.production_entry_gate.data_quality_gate = slow  # type: ignore[method-assign]
    decision = runner.run(entry_candidate=candidate(), research_signal=signal(), venue_snapshots=SNAPSHOTS, mode="paper")
    assert decision.passed is False
    assert "DATAQUALITYGATE_TIMEOUT" in decision.block_reasons
    assert decision.timed_out is True


def test_step173_hot_path_publishes_parallel_gate_event(tmp_path: Path) -> None:
    event_path = tmp_path / "events.jsonl"
    bus = LocalJsonlEventBus(path=event_path, dead_letter_path=tmp_path / "dead.jsonl")
    result = HotPathOrderService(event_bus=bus).process_entry_candidate(
        entry_candidate=candidate(),
        research_signal=signal(),
        venue_snapshots=SNAPSHOTS,
        risk_state={"daily_loss_pct": 0, "open_positions": 0, "consecutive_losses": 0},
        execution_state={"kill_switch_active": False, "reconciliation_ok": True},
        mode="paper",
    )
    assert result["status"] == "HOT_PATH_COMPLETED"
    assert result["parallel_gate_decision"]["status"] == "PARALLEL_GATES_PASSED"
    events = [json.loads(x) for x in event_path.read_text(encoding="utf-8").strip().splitlines()]
    event_types = {x["event_type"] for x in events}
    assert "decision.parallel_gate_runner" in event_types
    assert "decision.production_entry_gate" in event_types
