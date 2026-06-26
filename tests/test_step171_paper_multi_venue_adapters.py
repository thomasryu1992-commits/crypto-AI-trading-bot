from __future__ import annotations

from crypto_ai_system.execution.exchange_adapter_base import ExchangeAdapter, PAPER_ONLY_BLOCK_REASON
from crypto_ai_system.execution.extended_adapter import ExtendedAdapter
from crypto_ai_system.execution.hyperliquid_adapter import HyperliquidAdapter
from crypto_ai_system.execution.standx_adapter import StandXAdapter
from crypto_ai_system.execution.venue_router import route_paper_order_intent
from crypto_ai_system.trading.production_entry_gate import evaluate_production_entry_gate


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
    {
        "venue": "standx",
        "canonical_symbol": "BTC-PERP",
        "execution_symbol": "BTC-USD",
        "data_source": "standx_market",
        "mark_price": 100020,
        "index_price": 100002,
        "mid_price": 100020,
        "bid_price": 100010,
        "ask_price": 100030,
        "spread_bps": 2.0,
        "depth_notional": 500_000,
        "source_freshness_sec": 4,
        "orderbook_age_sec": 2,
        "websocket_lag_sec": 2,
        "last_trade_age_sec": 2,
        "dusd_peg_deviation": 0.001,
        "dusd_liquidity_status": "healthy",
    },
]


def order_intent(venue: str = "hyperliquid") -> dict:
    return {
        "order_intent_id": "oi_test_step171",
        "status": "CREATED",
        "mode": "paper",
        "venue": venue,
        "backup_venue": "extended",
        "canonical_symbol": "BTC-PERP",
        "execution_symbol": "BTC" if venue == "hyperliquid" else "BTC-USD",
        "side": "LONG",
        "order_type": "MARKET",
        "quantity": 0.01,
        "entry_price": 100000,
        "stop_loss": 99000,
        "take_profit": 103000,
        "idempotency_key": "test_step171_idem",
    }


def test_step171_adapters_share_exchange_adapter_interface() -> None:
    assert issubclass(ExtendedAdapter, ExchangeAdapter)
    assert issubclass(HyperliquidAdapter, ExchangeAdapter)
    assert issubclass(StandXAdapter, ExchangeAdapter)
    for cls in (ExtendedAdapter, HyperliquidAdapter, StandXAdapter):
        adapter = cls({"mid_price": 100000, "bid_price": 99999, "ask_price": 100001, "spread_bps": 0.2})
        for method in [
            "get_market_snapshot",
            "get_orderbook",
            "get_funding",
            "get_position",
            "get_open_orders",
            "place_order",
            "cancel_order",
            "reduce_position",
            "close_position",
            "reconcile",
        ]:
            assert callable(getattr(adapter, method))


def test_step171_paper_adapter_fills_without_live_order() -> None:
    adapter = HyperliquidAdapter(SNAPSHOTS[1])
    result = adapter.place_order(order_intent("hyperliquid"))
    assert result["status"] == "PAPER_FILLED"
    assert result["lifecycle_state"] == "FILLED"
    assert result["accepted"] is True
    assert result["live_order_executed"] is False
    assert result["venue"] == "hyperliquid"
    reconcile = adapter.reconcile(result["adapter_order_id"])
    assert reconcile["status"] == "PAPER_RECONCILED"
    assert reconcile["live_order_executed"] is False


def test_step171_router_selects_requested_healthy_paper_venue() -> None:
    result = route_paper_order_intent(order_intent("hyperliquid"), venue_snapshots=SNAPSHOTS, mode="paper")
    assert result["status"] == "ROUTED_TO_PAPER_ADAPTER"
    assert result["selected_venue"] == "hyperliquid"
    assert result["live_order_executed"] is False
    assert result["adapter_result"]["status"] == "PAPER_FILLED"


def test_step171_router_blocks_live_mode() -> None:
    intent = order_intent("extended")
    intent["mode"] = "live"
    result = route_paper_order_intent(intent, venue_snapshots=SNAPSHOTS, mode="live")
    assert result["status"] == "ROUTE_BLOCKED_NON_PAPER_MODE"
    assert PAPER_ONLY_BLOCK_REASON in result["block_reasons"]
    assert result["live_order_executed"] is False


def test_step171_standx_adapter_blocks_unsafe_dusd_even_in_paper() -> None:
    bad_snapshot = {**SNAPSHOTS[2], "dusd_peg_deviation": 0.05, "dusd_liquidity_status": "thin"}
    adapter = StandXAdapter(bad_snapshot)
    result = adapter.place_order(order_intent("standx"))
    assert result["status"] == "PAPER_REJECTED"
    assert "DUSD_RISK" in result["block_reasons"]
    assert result["live_order_executed"] is False


def test_step171_production_gate_order_intent_routes_to_paper_adapter() -> None:
    signal = {
        "signal_id": "rs_test_step171",
        "version": "research_signal_v2_step169_venue_extension",
        "symbol": "BTC-PERP",
        "close": 100000,
        "entry_side": "LONG",
        "entry_allowed": True,
        "entry_confidence": 0.70,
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
    candidate = {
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
        "idempotency_key": "test_step171_gate_intent",
    }
    gate = evaluate_production_entry_gate(
        candidate,
        signal,
        venue_snapshots=SNAPSHOTS,
        risk_state={"daily_loss_pct": 0, "open_positions": 0, "consecutive_losses": 0},
        execution_state={"kill_switch_active": False, "reconciliation_ok": True},
        mode="paper",
    )
    assert gate["order_intent_allowed"] is True
    routed = route_paper_order_intent(gate["order_intent"], venue_snapshots=SNAPSHOTS, mode="paper")
    assert routed["status"] == "ROUTED_TO_PAPER_ADAPTER"
    assert routed["selected_venue"] == "hyperliquid"
    assert routed["adapter_result"]["live_order_executed"] is False
