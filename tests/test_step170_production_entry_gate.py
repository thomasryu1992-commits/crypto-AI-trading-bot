from __future__ import annotations

from crypto_ai_system.trading.production_entry_gate import evaluate_production_entry_gate


def _signal(side: str = "LONG", risk_level: str = "normal") -> dict:
    return {
        "signal_id": "sig_step170",
        "symbol": "BTC-PERP",
        "entry_side": side,
        "entry_allowed": True,
        "entry_confidence": 0.7,
        "preferred_venue": "hyperliquid",
        "backup_venue": "extended",
        "trade_permission": {
            "allow_long": side == "LONG",
            "allow_short": side == "SHORT",
            "allow_new_position": True,
            "risk_level": risk_level,
            "position_size_multiplier": 1.0 if risk_level == "normal" else 0.5,
            "preferred_venue": "hyperliquid",
            "backup_venue": "extended",
        },
    }


def _candidate(**overrides) -> dict:
    data = {
        "strategy_id": "LONG_MAIN_PROD",
        "strategy_version": "v1.0.0",
        "strategy_status": "approved_live",
        "side": "LONG",
        "execution_source": "hyperliquid_market",
        "preferred_venue": "hyperliquid",
        "canonical_symbol": "BTC-PERP",
        "execution_symbol": "BTC",
        "quantity": 0.01,
        "entry_price": 100000,
        "stop_loss": 99500,
        "take_profit": 101500,
        "regular_bullish_signal": True,
        "close_above_ema50": True,
        "mtf_bias": "neutral",
        "strategy_condition_satisfied": True,
        "data_fresh": True,
        "reconciliation_ok": True,
    }
    data.update(overrides)
    return data


def _venues(**primary_overrides) -> list[dict]:
    primary = {
        "venue": "hyperliquid",
        "canonical_symbol": "BTC-PERP",
        "execution_symbol": "BTC",
        "data_source": "hyperliquid_market",
        "mark_price": 100000,
        "index_price": 100000,
        "bid_price": 99998,
        "ask_price": 100002,
        "mid_price": 100000,
        "spread_bps": 0.4,
        "depth_notional": 2_000_000,
        "source_freshness_sec": 2,
        "orderbook_age_sec": 1,
        "websocket_lag_sec": 1,
        "last_trade_age_sec": 1,
        "venue_live_allowed": False,
    }
    primary.update(primary_overrides)
    return [
        primary,
        {
            "venue": "extended",
            "canonical_symbol": "BTC-PERP",
            "execution_symbol": "BTC-USD",
            "data_source": "extended_market",
            "mark_price": 100005,
            "index_price": 100000,
            "bid_price": 100001,
            "ask_price": 100009,
            "mid_price": 100005,
            "spread_bps": 0.8,
            "depth_notional": 1_500_000,
            "source_freshness_sec": 3,
            "orderbook_age_sec": 1,
            "websocket_lag_sec": 1,
            "last_trade_age_sec": 1,
            "venue_live_allowed": False,
        },
    ]


def test_production_entry_gate_creates_paper_order_intent_for_valid_candidate():
    result = evaluate_production_entry_gate(
        _candidate(),
        _signal(),
        venue_snapshots=_venues(),
        risk_state={"daily_loss_pct": 0, "open_positions": 0},
        execution_state={"reconciliation_ok": True, "kill_switch_active": False},
        mode="paper",
    )
    assert result["order_intent_allowed"] is True
    assert result["status"] == "ORDER_INTENT_READY"
    assert result["order_intent"]["venue"] == "hyperliquid"
    assert result["order_intent"]["status"] == "CREATED"


def test_production_entry_gate_blocks_price_csv_as_order_source():
    result = evaluate_production_entry_gate(
        _candidate(execution_source="price_csv"),
        _signal(),
        venue_snapshots=_venues(),
        mode="paper",
    )
    assert result["order_intent_allowed"] is False
    assert "RESEARCH_ONLY_SOURCE_CANNOT_CREATE_ORDER_INTENT" in result["block_reasons"]


def test_production_entry_gate_blocks_price_divergence():
    result = evaluate_production_entry_gate(
        _candidate(),
        _signal(),
        venue_snapshots=_venues(mid_price=100000, mark_price=100000) + [
            {
                "venue": "standx",
                "canonical_symbol": "BTC-PERP",
                "execution_symbol": "BTC-USD",
                "data_source": "standx_market",
                "mark_price": 103000,
                "index_price": 103000,
                "bid_price": 102990,
                "ask_price": 103010,
                "mid_price": 103000,
                "spread_bps": 2,
                "depth_notional": 1_000_000,
                "source_freshness_sec": 1,
                "orderbook_age_sec": 1,
                "websocket_lag_sec": 1,
                "last_trade_age_sec": 1,
                "venue_live_allowed": False,
            }
        ],
        mode="paper",
    )
    assert result["order_intent_allowed"] is False
    assert "PRICE_DIVERGENCE" in result["block_reasons"]


def test_production_entry_gate_blocks_unapproved_live_strategy():
    result = evaluate_production_entry_gate(
        _candidate(venue_live_allowed=True, strategy_status="paper_test"),
        _signal(),
        venue_snapshots=[dict(x, venue_live_allowed=True) for x in _venues()],
        execution_state={"operator_approved": True, "reconciliation_ok": True},
        mode="live",
    )
    assert result["order_intent_allowed"] is False
    assert "STRATEGY_VERSION_NOT_APPROVED_LIVE" in result["block_reasons"]
