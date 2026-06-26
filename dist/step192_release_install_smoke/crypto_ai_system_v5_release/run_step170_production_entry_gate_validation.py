from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from crypto_ai_system.config import load_config
from crypto_ai_system.trading.production_entry_gate import evaluate_production_entry_gate


def _sample_research_signal() -> dict:
    return {
        "signal_id": "step170_validation_signal",
        "symbol": "BTC-PERP",
        "entry_side": "LONG",
        "entry_allowed": True,
        "entry_confidence": 0.72,
        "preferred_venue": "hyperliquid",
        "backup_venue": "extended",
        "exchange_market": "BTC",
        "close": 100000.0,
        "mtf_bias": "neutral",
        "trade_permission": {
            "allow_long": True,
            "allow_short": False,
            "allow_new_position": True,
            "risk_level": "normal",
            "position_size_multiplier": 1.0,
            "preferred_venue": "hyperliquid",
            "backup_venue": "extended",
            "exchange_execution_score": 0.91,
        },
    }


def _sample_candidate() -> dict:
    return {
        "strategy_id": "LONG_MAIN_PROD",
        "strategy_version": "v1.0.0",
        "strategy_status": "approved_live",
        "side": "LONG",
        "canonical_symbol": "BTC-PERP",
        "execution_symbol": "BTC",
        "execution_source": "hyperliquid_market",
        "preferred_venue": "hyperliquid",
        "quantity": 0.01,
        "entry_price": 100000.0,
        "stop_loss": 99500.0,
        "take_profit": 101500.0,
        "regular_bullish_signal": True,
        "close_above_ema50": True,
        "mtf_bias": "neutral",
        "strategy_condition_satisfied": True,
        "venue_live_allowed": False,
        "data_fresh": True,
        "reconciliation_ok": True,
    }


def _sample_venues() -> list[dict]:
    return [
        {
            "venue": "hyperliquid",
            "canonical_symbol": "BTC-PERP",
            "execution_symbol": "BTC",
            "data_source": "hyperliquid_market",
            "mark_price": 100002.0,
            "index_price": 100000.0,
            "bid_price": 99998.0,
            "ask_price": 100002.0,
            "mid_price": 100000.0,
            "spread_bps": 0.4,
            "depth_notional": 2500000,
            "source_freshness_sec": 2,
            "orderbook_age_sec": 1,
            "websocket_lag_sec": 1,
            "last_trade_age_sec": 1,
            "venue_live_allowed": False,
        },
        {
            "venue": "extended",
            "canonical_symbol": "BTC-PERP",
            "execution_symbol": "BTC-USD",
            "data_source": "extended_market",
            "mark_price": 100010.0,
            "index_price": 100000.0,
            "bid_price": 100006.0,
            "ask_price": 100014.0,
            "mid_price": 100010.0,
            "spread_bps": 0.8,
            "depth_notional": 1500000,
            "source_freshness_sec": 3,
            "orderbook_age_sec": 2,
            "websocket_lag_sec": 1,
            "last_trade_age_sec": 1,
            "venue_live_allowed": False,
        },
    ]


def main() -> None:
    root = Path(__file__).resolve().parent
    cfg = load_config(root)
    result = evaluate_production_entry_gate(
        _sample_candidate(),
        _sample_research_signal(),
        venue_snapshots=_sample_venues(),
        risk_state={"daily_loss_pct": 0, "open_positions": 0, "consecutive_losses": 0},
        execution_state={"reconciliation_ok": True, "kill_switch_active": False, "duplicate_candle_signal": False},
        mode="paper",
        cfg=cfg,
    )
    out_dir = root / "storage" / "latest"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "production_entry_gate_validation.json"
    out_path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    if not result.get("order_intent_allowed"):
        raise SystemExit(f"STEP170_PRODUCTION_ENTRY_GATE_VALIDATION_FAILED: {result.get('block_reasons')}")
    print("STEP170_PRODUCTION_ENTRY_GATE_VALIDATION_OK")
    print(f"selected_venue: {result.get('selected_venue')}")
    print(f"order_intent_allowed: {result.get('order_intent_allowed')}")


if __name__ == "__main__":
    main()
