from __future__ import annotations

from crypto_ai_system.data.data_source_policy import classify_data_source
from crypto_ai_system.venue import (
    build_default_symbol_mapping,
    can_create_live_order_intent,
    evaluate_dusd_status,
    evaluate_source_policy,
    evaluate_venue_health,
    normalize_venue_snapshot,
    rank_venues_by_health,
)


def test_step168_symbol_mapping_supports_three_venues() -> None:
    table = build_default_symbol_mapping()
    venues = {m.venue for m in table.by_canonical("BTC-PERP")}
    assert {"extended", "hyperliquid", "standx"}.issubset(venues)
    assert table.resolve("BTC-PERP", "standx").settlement_asset == "DUSD"
    assert table.resolve("BTC-PERP", "hyperliquid").execution_symbol == "BTC"


def test_step168_price_sample_and_fallback_cannot_create_live_order_intent() -> None:
    blocked_payloads = [
        {"source": "price_csv", "venue": "extended", "mode": "live", "venue_live_allowed": True},
        {"source": "price_data_binance_tradingview", "venue": "extended", "mode": "live", "venue_live_allowed": True},
        {"source": "sample_extended", "venue": "extended", "mode": "live", "venue_live_allowed": True, "is_sample": True},
        {"source": "fallback_price", "venue": "extended", "mode": "live", "venue_live_allowed": True, "is_fallback": True},
        {"source": "binance_futures", "venue": "extended", "mode": "live", "venue_live_allowed": True},
    ]
    for payload in blocked_payloads:
        decision = can_create_live_order_intent(payload)
        assert decision.order_intent_allowed is False
        assert decision.live_order_source_allowed is False
        assert decision.block_reasons


def test_step168_approved_execution_venue_can_be_live_source_only_when_clean() -> None:
    allowed = can_create_live_order_intent({"source": "extended_live", "venue": "extended", "mode": "live", "venue_live_allowed": True})
    assert allowed.live_order_source_allowed is True
    assert allowed.order_intent_allowed is True

    stale = can_create_live_order_intent({"source": "extended_live", "venue": "extended", "mode": "live", "venue_live_allowed": True, "data_fresh": False})
    assert stale.order_intent_allowed is False
    assert "VENUE_STALE" in stale.block_reasons

    no_approval = can_create_live_order_intent({"source": "hyperliquid_live", "venue": "hyperliquid", "mode": "live", "venue_live_allowed": False})
    assert no_approval.order_intent_allowed is False
    assert "VENUE_LIVE_NOT_APPROVED" in no_approval.block_reasons


def test_step168_legacy_data_source_policy_now_knows_v4_venues() -> None:
    assert classify_data_source("extended").trading_allowed is True
    assert classify_data_source("hyperliquid").trading_allowed is True
    assert classify_data_source("standx").trading_allowed is True
    assert classify_data_source("price_data_binance_tradingview").trading_allowed is False


def test_step168_venue_health_blocks_spread_depth_and_dusd_risk() -> None:
    healthy = evaluate_venue_health(
        {
            "venue": "hyperliquid",
            "source": "hyperliquid_live",
            "canonical_symbol": "BTC-PERP",
            "execution_symbol": "BTC",
            "mark_price": 100000,
            "index_price": 100000,
            "bid_price": 99999,
            "ask_price": 100001,
            "spread_bps": 0.2,
            "depth_notional": 1_000_000,
            "source_freshness_sec": 2,
            "orderbook_age_sec": 1,
            "websocket_lag_sec": 1,
            "last_trade_age_sec": 1,
            "venue_live_allowed": True,
        },
        mode="live",
    )
    assert healthy.healthy is True
    assert healthy.venue_live_allowed is True

    risky = evaluate_venue_health(
        {
            "venue": "standx",
            "source": "standx_live",
            "canonical_symbol": "BTC-PERP",
            "execution_symbol": "BTC-USD",
            "mark_price": 100000,
            "index_price": 100000,
            "bid_price": 99900,
            "ask_price": 100100,
            "spread_bps": 20,
            "depth_notional": 100,
            "source_freshness_sec": 2,
            "orderbook_age_sec": 1,
            "websocket_lag_sec": 1,
            "last_trade_age_sec": 1,
            "venue_live_allowed": True,
            "dusd_peg_deviation": 1.2,
            "dusd_liquidity_status": "low",
        },
        mode="live",
    )
    assert risky.healthy is False
    assert "SPREAD_TOO_WIDE" in risky.block_reasons
    assert "DEPTH_INSUFFICIENT" in risky.block_reasons
    assert "DUSD_RISK" in risky.block_reasons


def test_step168_snapshot_normalization_and_venue_rank() -> None:
    snap = normalize_venue_snapshot({
        "venue": "extended",
        "source": "extended_live",
        "symbol": "BTC-PERP",
        "bid": 99990,
        "ask": 100010,
        "mark": 100000,
        "depth_notional": 500000,
        "venue_live_allowed": True,
    })
    assert snap.mid_price == 100000
    assert snap.spread_bps > 0

    ranked = rank_venues_by_health([
        evaluate_venue_health({"venue": "extended", "source": "extended_live", "bid": 99990, "ask": 100010, "mark": 100000, "index": 100000, "depth_notional": 500000, "spread_bps": 2, "venue_live_allowed": True}),
        evaluate_venue_health({"venue": "standx", "source": "standx_live", "bid": 99000, "ask": 101000, "mark": 100000, "index": 100000, "depth_notional": 1, "spread_bps": 100, "venue_live_allowed": True, "dusd_liquidity_status": "low"}),
    ])
    assert ranked[0]["venue"] == "extended"
    assert ranked[0]["rank"] == 1


def test_step168_dusd_status_gate() -> None:
    ok = evaluate_dusd_status({"peg_price": 1.0, "dusd_available_balance": 1000, "dusd_liquidity_status": "healthy"})
    assert ok.healthy is True
    bad = evaluate_dusd_status({"peg_price": 0.985, "dusd_available_balance": 0, "dusd_liquidity_status": "low"})
    assert bad.healthy is False
    assert "DUSD_PEG_DEVIATION_TOO_HIGH" in bad.block_reasons
