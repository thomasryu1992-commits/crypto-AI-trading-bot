from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from crypto_ai_system.execution.venue_router import route_paper_order_intent
from crypto_ai_system.trading.production_entry_gate import evaluate_production_entry_gate
from crypto_ai_system.storage.latest import write_latest


def sample_venue_snapshots() -> list[dict]:
    return [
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
            "depth_notional": 2500000,
            "source_freshness_sec": 2,
            "orderbook_age_sec": 1,
            "websocket_lag_sec": 1,
            "last_trade_age_sec": 1,
            "venue_live_allowed": False,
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
            "depth_notional": 6000000,
            "source_freshness_sec": 1,
            "orderbook_age_sec": 1,
            "websocket_lag_sec": 1,
            "last_trade_age_sec": 1,
            "venue_live_allowed": False,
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
            "depth_notional": 500000,
            "source_freshness_sec": 4,
            "orderbook_age_sec": 2,
            "websocket_lag_sec": 2,
            "last_trade_age_sec": 2,
            "venue_live_allowed": False,
            "dusd_peg_deviation": 0.001,
            "dusd_liquidity_status": "healthy",
        },
    ]


def build_research_signal() -> dict:
    return {
        "signal_id": "rs_step171_validation",
        "version": "research_signal_v2_step169_venue_extension",
        "symbol": "BTC-PERP",
        "close": 100000,
        "entry_side": "LONG",
        "entry_allowed": True,
        "entry_confidence": 0.72,
        "data_source": "hyperliquid_market",
        "execution_source": "hyperliquid_market",
        "preferred_venue": "hyperliquid",
        "backup_venue": "extended",
        "venue_rank": [
            {"venue": "hyperliquid", "score": 0.91, "healthy": True},
            {"venue": "extended", "score": 0.85, "healthy": True},
            {"venue": "standx", "score": 0.62, "healthy": True},
        ],
        "exchange_execution_score": 0.91,
        "trade_permission": {
            "allow_long": True,
            "allow_short": False,
            "allow_new_position": True,
            "risk_level": "normal",
            "preferred_venue": "hyperliquid",
            "backup_venue": "extended",
            "venue_rank": [
                {"venue": "hyperliquid", "score": 0.91, "healthy": True},
                {"venue": "extended", "score": 0.85, "healthy": True},
            ],
            "exchange_execution_score": 0.91,
        },
        "mtf_bias": "neutral",
    }


def build_entry_candidate() -> dict:
    return {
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
        "idempotency_key": "step171_validation_intent",
    }


def main() -> None:
    snapshots = sample_venue_snapshots()
    gate_result = evaluate_production_entry_gate(
        build_entry_candidate(),
        build_research_signal(),
        venue_snapshots=snapshots,
        risk_state={"daily_loss_pct": 0, "open_positions": 0, "consecutive_losses": 0},
        execution_state={"kill_switch_active": False, "reconciliation_ok": True, "operator_approved": False},
        mode="paper",
    )
    route_result = route_paper_order_intent(gate_result.get("order_intent"), venue_snapshots=snapshots, mode="paper", storage_dir="storage")
    result = {
        "status": "STEP171_PAPER_MULTI_VENUE_VALIDATION_OK" if gate_result.get("order_intent_allowed") and route_result.get("status") == "ROUTED_TO_PAPER_ADAPTER" else "STEP171_PAPER_MULTI_VENUE_VALIDATION_FAILED",
        "gate_result": gate_result,
        "route_result": route_result,
    }
    write_latest(Path("storage/latest/step171_paper_multi_venue_validation.json"), result)
    Path("STEP171_BUILD_VALIDATION.json").write_text(json.dumps(result, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    print(result["status"])
    print(f"selected_venue: {route_result.get('selected_venue')}")
    print(f"paper_status: {(route_result.get('adapter_result') or {}).get('status')}")
    print(f"live_order_executed: {route_result.get('live_order_executed')}")


if __name__ == "__main__":
    main()
