from __future__ import annotations

from crypto_ai_system.config import load_config
from crypto_ai_system.research.research_signal_builder import build_research_signal
from crypto_ai_system.trading.permission_gate import trading_signal_payload_from_research_signal
from crypto_ai_system.venue import build_venue_execution_context


def _base_snapshot(**overrides):
    payload = {
        'timestamp': '2026-06-25 01:00:00+00:00',
        'symbol': 'BTC-PERP',
        'timeframe': 'PT1H',
        'exchange_market': 'BTC-USD',
        'data_quality_status': 'OK',
        'close': 100000,
        'score_total_score': 0.74,
        'score_bias': 'BULLISH',
        'score_structure': 0.7,
        'score_momentum': 0.4,
        'score_derivatives': 0.1,
        'score_exchange_flow': 0.0,
        'score_etf_flow': 0.0,
        'score_stablecoin_liquidity': -0.1,
        'score_risk': -0.1,
        'market_regime': 'TREND_UP',
        'market_condition': 'BULLISH_TREND_OPPORTUNITY',
        'mtf_bias': 'BULLISH',
        'mtf_alignment_score': 0.5,
        'spread_bps': 2,
        'funding_rate': 0.0001,
        'oi_change_pct': 0.01,
        'binance_derivatives_score': 0.1,
        'exchange_flow_score': 0.0,
        'etf_flow_score': 0.0,
        'stablecoin_liquidity_score': -0.1,
        'venue_health': [
            {
                'venue': 'extended',
                'source': 'extended_live',
                'canonical_symbol': 'BTC-PERP',
                'execution_symbol': 'BTC-USD',
                'mark_price': 100000,
                'index_price': 100000,
                'bid_price': 99990,
                'ask_price': 100010,
                'spread_bps': 2.0,
                'depth_notional': 500000,
                'source_freshness_sec': 5,
                'orderbook_age_sec': 2,
                'websocket_lag_sec': 1,
                'last_trade_age_sec': 1,
                'venue_live_allowed': True,
            },
            {
                'venue': 'hyperliquid',
                'source': 'hyperliquid_live',
                'canonical_symbol': 'BTC-PERP',
                'execution_symbol': 'BTC',
                'mark_price': 100001,
                'index_price': 100001,
                'bid_price': 99998,
                'ask_price': 100004,
                'spread_bps': 0.6,
                'depth_notional': 1000000,
                'source_freshness_sec': 3,
                'orderbook_age_sec': 1,
                'websocket_lag_sec': 1,
                'last_trade_age_sec': 1,
                'venue_live_allowed': True,
            },
            {
                'venue': 'standx',
                'source': 'standx_live',
                'canonical_symbol': 'BTC-PERP',
                'execution_symbol': 'BTC-USD',
                'mark_price': 100000,
                'index_price': 100000,
                'bid_price': 99900,
                'ask_price': 100100,
                'spread_bps': 20,
                'depth_notional': 100,
                'source_freshness_sec': 3,
                'orderbook_age_sec': 1,
                'websocket_lag_sec': 1,
                'last_trade_age_sec': 1,
                'venue_live_allowed': False,
                'dusd_peg_deviation': 1.2,
                'dusd_liquidity_status': 'low',
            },
        ],
    }
    payload.update(overrides)
    return payload


def test_step169_research_signal_contains_venue_rank_and_preferred_venue() -> None:
    cfg = load_config('.')
    signal = build_research_signal(_base_snapshot(), {'final_condition': 'BULLISH_TREND_OPPORTUNITY'}, cfg, source='extended')
    assert signal['version'] == 'research_signal_v2_step169_venue_extension'
    assert signal['entry_allowed'] is True
    assert signal['preferred_venue'] == 'hyperliquid'
    assert signal['backup_venue'] == 'extended'
    assert signal['venue_rank'][0]['venue'] == 'hyperliquid'
    assert signal['trade_permission']['preferred_venue'] == 'hyperliquid'
    assert signal['trade_permission']['venue_execution_allowed'] is True
    assert signal['exchange_execution_score'] > 0
    assert 'standx' in signal['venue_block_reasons']
    assert 'DUSD_RISK' in signal['venue_block_reasons']['standx']


def test_step169_permission_payload_passes_venue_fields_to_trading_layer() -> None:
    cfg = load_config('.')
    signal = build_research_signal(_base_snapshot(), {'final_condition': 'BULLISH_TREND_OPPORTUNITY'}, cfg, source='extended')
    payload = trading_signal_payload_from_research_signal(signal)
    assert payload['signal'] == 'LONG'
    assert payload['preferred_venue'] == 'hyperliquid'
    assert payload['backup_venue'] == 'extended'
    assert payload['exchange_execution_score'] == signal['exchange_execution_score']
    assert payload['venue_rank'][0]['venue'] == 'hyperliquid'
    assert 'standx' in payload['venue_block_reasons']


def test_step169_all_venues_blocked_prevents_new_position() -> None:
    cfg = load_config('.')
    blocked_venues = [
        {
            'venue': 'extended',
            'source': 'extended_live',
            'mark_price': 100000,
            'index_price': 100000,
            'bid_price': 99000,
            'ask_price': 101000,
            'spread_bps': 100,
            'depth_notional': 10,
            'venue_live_allowed': True,
        },
        {
            'venue': 'hyperliquid',
            'source': 'hyperliquid_live',
            'mark_price': 100000,
            'index_price': 100000,
            'bid_price': 99000,
            'ask_price': 101000,
            'spread_bps': 100,
            'depth_notional': 10,
            'venue_live_allowed': True,
        },
    ]
    signal = build_research_signal(_base_snapshot(venue_health=blocked_venues), {'final_condition': 'BULLISH_TREND_OPPORTUNITY'}, cfg, source='extended')
    assert signal['entry_allowed'] is False
    assert signal['trade_permission']['allow_new_position'] is False
    assert signal['trade_permission']['risk_level'] == 'blocked'
    assert 'NO_ELIGIBLE_EXECUTION_VENUE' in signal['block_reasons']
    assert signal['preferred_venue'] is None


def test_step169_build_venue_context_allows_missing_venue_data_without_hard_block_by_default() -> None:
    context = build_venue_execution_context({}, mode='paper')
    assert context.venue_execution_allowed is True
    assert context.preferred_venue is None
    strict = build_venue_execution_context({}, mode='paper', require_venue_data=True)
    assert strict.venue_execution_allowed is False
    assert 'VENUE_DATA_MISSING' in strict.flattened_venue_block_reasons
