from __future__ import annotations

from datetime import timedelta

from crypto_ai_system.auth.auth_health_monitor import evaluate_standx_auth_health
from crypto_ai_system.auth.standx_auth_daemon import StandXAuthDaemon
from crypto_ai_system.auth.standx_token_cache import StandXTokenCache, utc_now
from crypto_ai_system.execution.shadow_exchange_adapter import ShadowExchangeAdapter
from crypto_ai_system.execution.standx_adapter import StandXAdapter
from crypto_ai_system.venue.venue_health_gate import VenueHealthGate


def standx_snapshot(**overrides):
    base = {
        "venue": "standx",
        "canonical_symbol": "BTC-PERP",
        "execution_symbol": "BTC-USD",
        "data_source": "standx_market",
        "mark_price": 100000,
        "index_price": 100001,
        "mid_price": 100000,
        "bid_price": 99998,
        "ask_price": 100002,
        "spread_bps": 0.4,
        "depth_notional": 1_000_000,
        "source_freshness_sec": 1,
        "orderbook_age_sec": 1,
        "websocket_lag_sec": 1,
        "last_trade_age_sec": 1,
        "requires_standx_auth_daemon": True,
        "standx_auth_config": {"enabled": True, "min_token_ttl_sec_for_order": 60},
    }
    base.update(overrides)
    return base


def order_intent(**overrides):
    base = {
        "order_intent_id": "oi_step175_standx",
        "status": "CREATED",
        "mode": "shadow",
        "venue": "standx",
        "canonical_symbol": "BTC-PERP",
        "execution_symbol": "BTC-USD",
        "side": "LONG",
        "order_type": "market",
        "quantity": 0.01,
        "entry_price": 100000,
        "idempotency_key": "step175_standx",
    }
    base.update(overrides)
    return base


def test_step175_token_cache_blocks_missing_token() -> None:
    cache = StandXTokenCache()
    status = cache.status(min_ttl_sec_for_order=60).to_dict()
    assert status["usable_for_order"] is False
    assert "STANDX_TOKEN_MISSING" in status["block_reasons"]


def test_step175_auth_daemon_refreshes_cache_outside_adapter() -> None:
    cache = StandXTokenCache()
    daemon = StandXAuthDaemon(cache=cache, cfg={"enabled": True, "min_token_ttl_sec_for_order": 60})
    result = daemon.refresh_if_needed().to_dict()
    assert result["status"] == "AUTH_TOKEN_REFRESHED"
    assert result["refreshed"] is True
    assert cache.status(min_ttl_sec_for_order=60).usable_for_order is True


def test_step175_standx_auth_health_fail_closed_when_required_and_missing() -> None:
    health = evaluate_standx_auth_health(standx_snapshot(), cfg={"enabled": True, "min_token_ttl_sec_for_order": 60}, mode="shadow").to_dict()
    assert health["healthy"] is False
    assert "STANDX_TOKEN_MISSING" in health["block_reasons"]


def test_step175_standx_adapter_does_not_refresh_and_blocks_missing_token() -> None:
    result = StandXAdapter(standx_snapshot()).place_order(order_intent(mode="paper"))
    assert result["accepted"] is False
    assert result["live_order_executed"] is False
    assert "STANDX_AUTH_BLOCKED" in result["block_reasons"]


def test_step175_standx_adapter_accepts_when_valid_token_cache_present() -> None:
    expires = (utc_now() + timedelta(minutes=30)).isoformat()
    snapshot = standx_snapshot(standx_auth={"token": "valid", "expires_at": expires})
    result = StandXAdapter(snapshot).place_order(order_intent(mode="paper"))
    assert result["accepted"] is True
    assert result["status"] == "PAPER_FILLED"
    assert result["live_order_executed"] is False


def test_step175_shadow_adapter_blocks_standx_without_token() -> None:
    result = ShadowExchangeAdapter("standx", standx_snapshot()).send_shadow_order(order_intent())
    assert result["accepted"] is False
    assert "STANDX_AUTH_BLOCKED" in result["block_reasons"]
    assert result["shadow_payload"]["network_send_performed"] is False


def test_step175_venue_health_gate_includes_standx_auth_block() -> None:
    result = VenueHealthGate().evaluate(venue_snapshots=[standx_snapshot()], selected_venue="standx", mode="shadow")
    assert result["passed"] is False
    assert "STANDX_TOKEN_MISSING" in result["block_reasons"]
    assert "standx_auth_health" in result["details"]
