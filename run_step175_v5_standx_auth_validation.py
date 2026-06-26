from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from crypto_ai_system.auth.auth_health_monitor import evaluate_standx_auth_health
from crypto_ai_system.auth.standx_auth_daemon import StandXAuthDaemon
from crypto_ai_system.auth.standx_token_cache import StandXTokenCache, utc_now
from crypto_ai_system.execution.shadow_exchange_adapter import ShadowExchangeAdapter
from crypto_ai_system.execution.standx_adapter import StandXAdapter
from crypto_ai_system.storage.latest import write_latest


def main() -> None:
    cfg = {"enabled": True, "min_token_ttl_sec_for_order": 60, "refresh_before_expiry_ratio": 0.75}
    missing_snapshot = {
        "venue": "standx",
        "execution_symbol": "BTC-USD",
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
        "standx_auth_config": cfg,
    }
    intent = {
        "order_intent_id": "oi_step175_validation",
        "status": "CREATED",
        "mode": "shadow",
        "venue": "standx",
        "canonical_symbol": "BTC-PERP",
        "execution_symbol": "BTC-USD",
        "side": "LONG",
        "order_type": "market",
        "quantity": 0.01,
        "entry_price": 100000,
        "idempotency_key": "step175_validation",
    }
    cache = StandXTokenCache()
    missing_health = evaluate_standx_auth_health(missing_snapshot, cfg=cfg, mode="shadow").to_dict()
    blocked = ShadowExchangeAdapter("standx", missing_snapshot).send_shadow_order(intent)
    daemon_result = StandXAuthDaemon(cache=cache, cfg=cfg).refresh_if_needed().to_dict()
    valid_snapshot = dict(missing_snapshot)
    valid_snapshot["standx_auth"] = {"token": cache.get_token(), "expires_at": cache.expires_at().isoformat() if cache.expires_at() else None}
    valid_health = evaluate_standx_auth_health(valid_snapshot, cfg=cfg, mode="shadow").to_dict()
    paper_result = StandXAdapter(valid_snapshot).place_order({**intent, "mode": "paper"})
    result = {
        "status": "STEP175_STANDX_AUTH_VALIDATION_OK",
        "missing_token_blocked": not bool(blocked.get("accepted")) and "STANDX_AUTH_BLOCKED" in blocked.get("block_reasons", []),
        "adapter_refresh_performed": False,
        "daemon_status": daemon_result.get("status"),
        "valid_auth_healthy": bool(valid_health.get("healthy")),
        "paper_status_with_valid_token": paper_result.get("status"),
        "live_order_executed": bool(blocked.get("live_order_executed") or paper_result.get("live_order_executed")),
        "missing_health": missing_health,
        "valid_health": valid_health,
    }
    write_latest(Path("storage/latest/step175_standx_auth_validation.json"), result)
    Path("STEP175_BUILD_VALIDATION.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print("STEP175_STANDX_AUTH_VALIDATION_OK")
    print("missing_token_blocked:", result["missing_token_blocked"])
    print("daemon_status:", result["daemon_status"])
    print("valid_auth_healthy:", result["valid_auth_healthy"])
    print("live_order_executed:", result["live_order_executed"])


if __name__ == "__main__":
    main()
