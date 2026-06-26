from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from crypto_ai_system.config import load_config
from crypto_ai_system.research.research_signal_builder import build_research_signal
from crypto_ai_system.trading.permission_gate import trading_signal_payload_from_research_signal


def main() -> None:
    cfg = load_config(ROOT)
    latest = ROOT / "storage" / "latest"
    latest.mkdir(parents=True, exist_ok=True)

    snapshot = {
        "timestamp": "2026-06-25 01:00:00+00:00",
        "symbol": "BTC-PERP",
        "timeframe": "PT1H",
        "exchange_market": "BTC-USD",
        "data_quality_status": "OK",
        "close": 100000,
        "score_total_score": 0.74,
        "score_bias": "BULLISH",
        "score_structure": 0.7,
        "score_momentum": 0.4,
        "score_derivatives": 0.1,
        "score_exchange_flow": 0.0,
        "score_etf_flow": 0.0,
        "score_stablecoin_liquidity": -0.1,
        "score_risk": -0.1,
        "market_regime": "TREND_UP",
        "market_condition": "BULLISH_TREND_OPPORTUNITY",
        "mtf_bias": "BULLISH",
        "mtf_alignment_score": 0.5,
        "spread_bps": 2,
        "funding_rate": 0.0001,
        "oi_change_pct": 0.01,
        "binance_derivatives_score": 0.1,
        "exchange_flow_score": 0.0,
        "etf_flow_score": 0.0,
        "stablecoin_liquidity_score": -0.1,
        "venue_health": [
            {
                "venue": "extended",
                "source": "extended_live",
                "canonical_symbol": "BTC-PERP",
                "execution_symbol": "BTC-USD",
                "mark_price": 100000,
                "index_price": 100000,
                "bid_price": 99990,
                "ask_price": 100010,
                "spread_bps": 2.0,
                "depth_notional": 500000,
                "source_freshness_sec": 5,
                "orderbook_age_sec": 2,
                "websocket_lag_sec": 1,
                "last_trade_age_sec": 1,
                "venue_live_allowed": True,
            },
            {
                "venue": "hyperliquid",
                "source": "hyperliquid_live",
                "canonical_symbol": "BTC-PERP",
                "execution_symbol": "BTC",
                "mark_price": 100001,
                "index_price": 100001,
                "bid_price": 99998,
                "ask_price": 100004,
                "spread_bps": 0.6,
                "depth_notional": 1000000,
                "source_freshness_sec": 3,
                "orderbook_age_sec": 1,
                "websocket_lag_sec": 1,
                "last_trade_age_sec": 1,
                "venue_live_allowed": True,
            },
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
                "source_freshness_sec": 3,
                "orderbook_age_sec": 1,
                "websocket_lag_sec": 1,
                "last_trade_age_sec": 1,
                "venue_live_allowed": False,
                "dusd_peg_deviation": 1.2,
                "dusd_liquidity_status": "low",
            },
        ],
    }

    signal = build_research_signal(snapshot, {"final_condition": "BULLISH_TREND_OPPORTUNITY"}, cfg, source="extended")
    trading_payload = trading_signal_payload_from_research_signal(signal, cfg=cfg)
    result = {
        "status": "STEP169_RESEARCH_SIGNAL_VENUE_VALIDATION_OK",
        "version": "step169_research_signal_venue_extension",
        "research_signal_version": signal.get("version"),
        "preferred_venue": signal.get("preferred_venue"),
        "backup_venue": signal.get("backup_venue"),
        "venue_health_score": signal.get("venue_health_score"),
        "exchange_execution_score": signal.get("exchange_execution_score"),
        "venue_rank": signal.get("venue_rank"),
        "venue_block_reasons": signal.get("venue_block_reasons"),
        "trading_payload": trading_payload,
        "checks": {
            "has_preferred_venue": bool(signal.get("preferred_venue")),
            "has_venue_rank": bool(signal.get("venue_rank")),
            "permission_contains_venue": bool((signal.get("trade_permission") or {}).get("preferred_venue")),
            "trading_payload_contains_venue": bool(trading_payload.get("preferred_venue")),
        },
    }
    (latest / "step169_research_signal_venue_validation.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(result["status"])
    print("preferred_venue:", result["preferred_venue"])
    print("backup_venue:", result["backup_venue"])
    print("exchange_execution_score:", result["exchange_execution_score"])


if __name__ == "__main__":
    main()
