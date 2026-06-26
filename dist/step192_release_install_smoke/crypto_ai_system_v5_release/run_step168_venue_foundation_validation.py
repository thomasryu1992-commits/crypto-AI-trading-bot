from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from crypto_ai_system.config import load_config
from crypto_ai_system.venue import (
    build_default_symbol_mapping,
    can_create_live_order_intent,
    evaluate_venue_health,
    rank_venues_by_health,
)


def main() -> None:
    root = ROOT
    cfg = load_config(root)
    latest = root / "storage" / "latest"
    latest.mkdir(parents=True, exist_ok=True)

    mapping_table = build_default_symbol_mapping(cfg.get("venue.symbol_mapping", {}))
    mappings = mapping_table.to_dict()

    sample_payloads = [
        {
            "venue": "extended",
            "source": "extended_live",
            "canonical_symbol": "BTC-PERP",
            "execution_symbol": "BTC-USD",
            "mark_price": 100000,
            "index_price": 100000,
            "bid_price": 99990,
            "ask_price": 100010,
            "spread_bps": 2,
            "depth_notional": 500000,
            "source_freshness_sec": 5,
            "orderbook_age_sec": 2,
            "websocket_lag_sec": 1,
            "last_trade_age_sec": 2,
            "venue_live_allowed": True,
        },
        {
            "venue": "hyperliquid",
            "source": "hyperliquid_live",
            "canonical_symbol": "BTC-PERP",
            "execution_symbol": "BTC",
            "mark_price": 100002,
            "index_price": 100001,
            "bid_price": 99998,
            "ask_price": 100006,
            "spread_bps": 0.8,
            "depth_notional": 850000,
            "source_freshness_sec": 4,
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
            "mark_price": 100004,
            "index_price": 100001,
            "bid_price": 99970,
            "ask_price": 100030,
            "spread_bps": 6.0,
            "depth_notional": 5000,
            "source_freshness_sec": 5,
            "orderbook_age_sec": 2,
            "websocket_lag_sec": 1,
            "last_trade_age_sec": 2,
            "venue_live_allowed": False,
            "dusd_peg_deviation": 0.8,
            "dusd_available_balance": 0,
            "dusd_liquidity_status": "low",
        },
    ]

    health = [evaluate_venue_health(x, mode="live", max_spread_bps=5, min_depth_notional=10000).to_dict() for x in sample_payloads]
    venue_rank = rank_venues_by_health(health)

    source_policy_checks = {
        "price_csv_live_blocked": can_create_live_order_intent({"source": "price_csv", "venue": "extended", "mode": "live", "venue_live_allowed": True}).to_dict(),
        "sample_live_blocked": can_create_live_order_intent({"source": "sample_extended", "venue": "extended", "mode": "live", "venue_live_allowed": True, "is_sample": True}).to_dict(),
        "fallback_live_blocked": can_create_live_order_intent({"source": "fallback_price", "venue": "extended", "mode": "live", "venue_live_allowed": True, "is_fallback": True}).to_dict(),
        "extended_live_allowed": can_create_live_order_intent({"source": "extended_live", "venue": "extended", "mode": "live", "venue_live_allowed": True}).to_dict(),
    }

    result = {
        "status": "STEP168_VENUE_FOUNDATION_VALIDATION_OK",
        "version": "step168_v4_venue_schema_source_policy",
        "supported_execution_venues": cfg.get("venue.supported_execution_venues", ["extended", "hyperliquid", "standx"]),
        "symbol_mappings": mappings,
        "venue_health": health,
        "venue_rank": venue_rank,
        "source_policy_checks": source_policy_checks,
        "live_source_policy_passed": (
            source_policy_checks["price_csv_live_blocked"]["order_intent_allowed"] is False
            and source_policy_checks["sample_live_blocked"]["order_intent_allowed"] is False
            and source_policy_checks["fallback_live_blocked"]["order_intent_allowed"] is False
            and source_policy_checks["extended_live_allowed"]["live_order_source_allowed"] is True
        ),
    }

    (latest / "step168_venue_foundation_validation.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(result["status"])
    print("live_source_policy_passed:", result["live_source_policy_passed"])
    print("top_venue:", venue_rank[0]["venue"] if venue_rank else "NONE")


if __name__ == "__main__":
    main()
