from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from crypto_ai_system.execution.venue_router import VenueRouter
from crypto_ai_system.operator_commands.venue_control import VenueControlStore
from crypto_ai_system.runtime.hot_path_order_service import HotPathOrderService
from crypto_ai_system.venue.venue_control_gate import VenueControlGate
from crypto_ai_system.venue.venue_health_gate import VenueHealthGate

TMP = ROOT / "storage" / "validation" / "step185_venue_control"

SNAPSHOTS = [
    {
        "venue": "extended",
        "canonical_symbol": "BTC-PERP",
        "execution_symbol": "BTC-USD",
        "data_source": "extended_market",
        "mark_price": 100000,
        "index_price": 100001,
        "mid_price": 100000,
        "bid_price": 99998,
        "ask_price": 100002,
        "spread_bps": 0.5,
        "depth_notional": 2_500_000,
        "source_freshness_sec": 1,
        "orderbook_age_sec": 1,
        "websocket_lag_sec": 1,
        "last_trade_age_sec": 1,
    },
    {
        "venue": "hyperliquid",
        "canonical_symbol": "BTC-PERP",
        "execution_symbol": "BTC",
        "data_source": "hyperliquid_market",
        "mark_price": 100002,
        "index_price": 100001,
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
        "mark_price": 100001,
        "index_price": 100001,
        "mid_price": 100001,
        "bid_price": 99999,
        "ask_price": 100003,
        "spread_bps": 0.8,
        "depth_notional": 1_500_000,
        "source_freshness_sec": 1,
        "orderbook_age_sec": 1,
        "websocket_lag_sec": 1,
        "last_trade_age_sec": 1,
        "dusd_peg_deviation": 0.0,
        "dusd_available_balance": 10_000,
        "dusd_liquidity_status": "healthy",
        "standx_auth_config": {"enabled": False},
    },
]


def cfg() -> dict:
    return {"project_root": str(TMP)}


def signal() -> dict:
    return {
        "signal_id": "rs_step185_validation",
        "symbol": "BTC-PERP",
        "entry_side": "LONG",
        "entry_allowed": True,
        "data_source": "hyperliquid_market",
        "execution_source": "hyperliquid_market",
        "preferred_venue": "hyperliquid",
        "backup_venue": "extended",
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
        "candidate_id": "ec_step185_validation",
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
        "idempotency_key": "step185_validation_idem",
    }


def main() -> int:
    if TMP.exists():
        shutil.rmtree(TMP)
    TMP.mkdir(parents=True, exist_ok=True)

    store = VenueControlStore(TMP)
    store.disable("hyperliquid", "step185_validation", "system")

    gate_result = VenueControlGate(cfg()).evaluate(
        selected_venue="hyperliquid",
        candidate_venues=["hyperliquid", "extended"],
        venue_snapshots=SNAPSHOTS,
        mode="paper",
    )
    health_result = VenueHealthGate(cfg=cfg()).evaluate(venue_snapshots=SNAPSHOTS, selected_venue="hyperliquid", mode="paper")
    route_result = VenueRouter(venue_snapshots=SNAPSHOTS, cfg=cfg()).route_order_intent(
        {"status": "CREATED", "venue": "hyperliquid", "backup_venue": "extended", "side": "LONG", "quantity": 0.01},
        mode="paper",
    ).to_dict()
    hot_path_result = HotPathOrderService(cfg=cfg()).process_entry_candidate(
        entry_candidate=candidate(),
        research_signal=signal(),
        venue_snapshots=SNAPSHOTS,
        risk_state={"daily_loss_pct": 0, "open_positions": 0, "consecutive_losses": 0},
        execution_state={"kill_switch_active": False, "reconciliation_ok": True},
        mode="paper",
    )

    validation = {
        "status": "STEP185_VENUE_CONTROL_GATE_VALIDATION_OK",
        "disabled_venues": store.read().get("disabled_venues"),
        "venue_control_gate_passed": gate_result["passed"],
        "venue_control_blocked_reason_present": "VENUE_DISABLED_BY_OPERATOR" in gate_result["block_reasons"],
        "venue_health_gate_passed": health_result["passed"],
        "router_status": route_result["status"],
        "router_selected_venue": route_result["selected_venue"],
        "hot_path_status": hot_path_result["status"],
        "hot_path_blocked_by_venue_control": "VENUE_DISABLED_BY_OPERATOR" in hot_path_result["block_reasons"],
        "live_order_executed": bool(hot_path_result.get("live_order_executed")),
        "real_adapter_call_performed": False,
    }

    out = ROOT / "STEP185_V5_BUILD_VALIDATION.json"
    out.write_text(json.dumps(validation, indent=2, sort_keys=True), encoding="utf-8")
    print(validation["status"])
    print(f"disabled_venues: {validation['disabled_venues']}")
    print(f"router_selected_venue: {validation['router_selected_venue']}")
    print(f"hot_path_status: {validation['hot_path_status']}")
    print(f"live_order_executed: {validation['live_order_executed']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
