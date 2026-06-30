from __future__ import annotations

from config.settings import MAX_ORDER_NOTIONAL_USDT, ORDER_INTENT_PATH, ORDER_RESULT_PATH, TRADE_DECISION_PATH
from core.json_io import atomic_write_json, read_json
from core.time_utils import utc_now_iso
from core.event_log import log_event
from crypto_ai_system.execution.idempotency import enrich_order_identity
from crypto_ai_system.execution.live_guard import run_live_readiness_check


ORDER_EXECUTOR_MODE = "GUARDED_REVIEW_ONLY"
LIVE_TRADING_ALLOWED_BY_THIS_MODULE = False
ADAPTER_ROUTING_ENABLED_BY_THIS_MODULE = False
EXTERNAL_ORDER_SUBMISSION_PERFORMED = False


def build_order_intent(trade_decision: dict) -> dict:
    if not trade_decision.get("allow_order_intent", False):
        return {
            "created_at": utc_now_iso(),
            "state": "REJECTED",
            "status": "NO_ORDER_INTENT",
            "reason": trade_decision.get("final_decision"),
        }

    direction = trade_decision.get("direction")
    side = "BUY" if direction == "LONG" else "SELL"
    intent = {
        "created_at": utc_now_iso(),
        "state": "CREATED",
        "status": "ORDER_INTENT_CREATED",
        "symbol": trade_decision.get("research", {}).get("symbol", "BTCUSDT"),
        "direction": direction,
        "side": side,
        "order_type": "MARKET_SHADOW",
        "notional_usdt": MAX_ORDER_NOTIONAL_USDT,
        "source_decision": trade_decision.get("final_decision"),
        "confidence": trade_decision.get("confidence", 0),
        "strategy_id": "research_bridge_v2",
        "signal_id": trade_decision.get("final_decision", "unknown_signal"),
        "candle_time": trade_decision.get("data_health", {}).get("latest_candle_time") or trade_decision.get("created_at"),
    }
    return enrich_order_identity(intent)


def execute_order_intent(intent: dict) -> dict:
    readiness = run_live_readiness_check()

    if intent.get("status") != "ORDER_INTENT_CREATED":
        result = {
            "created_at": utc_now_iso(),
            "state": "REJECTED",
            "status": "NO_ORDER",
            "mode": "SKIPPED",
            "intent": intent,
            "readiness": readiness,
        }
    elif not readiness.get("ready", False):
        result = {
            "created_at": utc_now_iso(),
            "state": "VALIDATED",
            "status": "SHADOW_ONLY",
            "mode": "LIVE_BLOCKED_SHADOW_EXECUTION",
            "intent": intent,
            "readiness": readiness,
            "exchange_order_id": None,
            "filled": False,
        }
    else:
        result = {
            "created_at": utc_now_iso(),
            "state": "UNKNOWN",
            "status": "TESTNET_REQUIRED_BEFORE_LIVE",
            "mode": "GUARDED_BLOCK",
            "intent": intent,
            "readiness": readiness,
            "exchange_order_id": None,
            "filled": False,
        }

    result["order_executor_mode"] = ORDER_EXECUTOR_MODE
    result["live_trading_allowed_by_this_module"] = LIVE_TRADING_ALLOWED_BY_THIS_MODULE
    result["adapter_routing_enabled_by_this_module"] = ADAPTER_ROUTING_ENABLED_BY_THIS_MODULE
    result["external_order_submission_performed"] = EXTERNAL_ORDER_SUBMISSION_PERFORMED
    atomic_write_json(ORDER_RESULT_PATH, result)
    log_event("order_execution_attempted", {"status": result["status"], "state": result["state"], "client_order_id": intent.get("client_order_id")})
    return result


def place_order(order: dict) -> dict:
    """Legacy test-compatible hard block for direct order placement.

    Real orders must go through build_order_intent -> execute_order_intent, and live
    execution remains disabled unless all explicit safety gates pass.
    """
    result = {
        "created_at": utc_now_iso(),
        "status": "BLOCKED_STEP80",
        "state": "REJECTED",
        "mode": "DIRECT_ORDER_BLOCKED",
        "reason": "direct place_order is disabled; use guarded order intent pipeline",
        "order": order,
        "order_executor_mode": ORDER_EXECUTOR_MODE,
        "live_trading_allowed_by_this_module": LIVE_TRADING_ALLOWED_BY_THIS_MODULE,
        "adapter_routing_enabled_by_this_module": ADAPTER_ROUTING_ENABLED_BY_THIS_MODULE,
        "external_order_submission_performed": EXTERNAL_ORDER_SUBMISSION_PERFORMED,
    }
    atomic_write_json(ORDER_RESULT_PATH, result)
    log_event("direct_order_blocked", {"status": result["status"]})
    return result


def execute_order_with_risk_check(
    *,
    symbol: str,
    side: str,
    quantity: float,
    price: float | None = None,
    current_price: float | None = None,
    storage_dir: str | None = None,
    metadata: dict | None = None,
) -> dict:
    """Guarded review-only compatibility boundary for order-executor bridge callers.

    This function intentionally does not submit exchange orders. It creates a
    deterministic blocked/review-only result that preserves request metadata for
    downstream audit flows.
    """
    request = {
        "created_at": utc_now_iso(),
        "request_id": f"order_request_{utc_now_iso()}",
        "symbol": symbol,
        "side": side,
        "quantity": quantity,
        "price": price,
        "current_price": current_price,
        "metadata": dict(metadata or {}),
    }
    result = {
        "created_at": utc_now_iso(),
        "status": "GUARDED_REVIEW_ONLY_BLOCKED",
        "state": "REJECTED",
        "mode": ORDER_EXECUTOR_MODE,
        "executed": False,
        "filled": False,
        "exchange_order_id": None,
        "reason": "canonical order executor bridge is review-only; external order submission is disabled",
        "order_request": request,
        "live_trading_allowed_by_this_module": LIVE_TRADING_ALLOWED_BY_THIS_MODULE,
        "adapter_routing_enabled_by_this_module": ADAPTER_ROUTING_ENABLED_BY_THIS_MODULE,
        "external_order_submission_performed": EXTERNAL_ORDER_SUBMISSION_PERFORMED,
    }
    log_event("order_executor_bridge_blocked", {"status": result["status"], "symbol": symbol, "side": side})
    return result


def run_order_executor() -> dict:
    decision = read_json(TRADE_DECISION_PATH, {})
    intent = build_order_intent(decision)
    atomic_write_json(ORDER_INTENT_PATH, intent)
    return execute_order_intent(intent)


def main() -> None:
    result = run_order_executor()
    print(f"Order executor: {result['status']} state={result['state']}")


if __name__ == "__main__":
    main()
