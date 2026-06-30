from __future__ import annotations

from config.settings import RESEARCH_DECISION_PATH, RESEARCH_RESULT_PATH, RESEARCH_SIGNAL_PATH
from core.json_io import atomic_write_json, read_json
from crypto_ai_system.utils.audit import utc_now_canonical
from crypto_ai_system.trading.order_id_chain import ORDER_ID_CHAIN_VERSION, decision_id_from_signal
from core.event_log import log_event


RESEARCH_DECISION_MODE = "DECISION_GENERATION_ONLY"
TRADING_EXECUTION_ENABLED_BY_THIS_MODULE = False
ORDER_ROUTING_ENABLED_BY_THIS_MODULE = False


def run_research_decision() -> dict:
    research = read_json(RESEARCH_RESULT_PATH, {})
    research_signal = read_json(RESEARCH_SIGNAL_PATH, {})
    if not research and not research_signal:
        raise RuntimeError("No research result or ResearchSignal found.")

    scenario = research.get("scenario") or research_signal.get("market_condition") or research_signal.get("scenario")
    timing = research.get("signal_timing") or research_signal.get("signal_timing")
    score = float(research.get("scores", {}).get("final_score", research_signal.get("score_total_score", 0)))

    bias = "NEUTRAL"
    if scenario in {"Bullish", "Constructive"} and timing not in {"Data-Blocked", "Late"}:
        bias = "ALLOW_LONG_BIAS"
    elif scenario in {"Bearish", "Cautious"}:
        bias = "ALLOW_SHORT_OR_RISK_OFF"

    # Step280 runtime hygiene: avoid global latest ResearchSignal state leaking into
    # isolated legacy research-result tests/runs. A ResearchSignal permission override
    # is only authoritative when the research result explicitly references the same
    # research_signal_id, or when no legacy research result is supplied.
    research_signal_id = str(research_signal.get("research_signal_id") or research_signal.get("signal_id") or "")
    research_result_signal_id = str(research.get("research_signal_id") or research.get("signal_id") or "")
    signal_permission_authoritative = (
        bool(research_signal)
        and (not research or (bool(research_result_signal_id) and research_result_signal_id == research_signal_id))
    )
    trade_permission = (
        research_signal.get("trade_permission")
        if signal_permission_authoritative and isinstance(research_signal.get("trade_permission"), dict)
        else {}
    )
    side = "LONG" if bias == "ALLOW_LONG_BIAS" else "SHORT" if bias == "ALLOW_SHORT_OR_RISK_OFF" and scenario == "Bearish" else "NONE"
    decision_seed = {"side": side, "scenario": scenario, "final_score": score, "created_from": "step271_research_decision"}
    decision_id = decision_id_from_signal(research_signal, decision_seed)

    decision = {
        "created_at": utc_now_canonical(),
        "created_at_utc": utc_now_canonical(),
        "decision_id": decision_id,
        "decision_version": ORDER_ID_CHAIN_VERSION,
        "research_signal_id": research_signal_id if signal_permission_authoritative or not research else research_result_signal_id,
        "profile_id": str(research_signal.get("profile_id") or ""),
        "data_snapshot_id": str(research_signal.get("data_snapshot_id") or ""),
        "feature_snapshot_id": str(research_signal.get("feature_snapshot_id") or "") if signal_permission_authoritative or not research else "",
        "signal_permission_authoritative": signal_permission_authoritative,
        "side": side,
        "research_bias": bias,
        "scenario": scenario,
        "signal_quality": research.get("signal_quality"),
        "signal_timing": timing,
        "final_score": score,
        "allow_long": bool(trade_permission.get("allow_long", bias == "ALLOW_LONG_BIAS")),
        "allow_short": bool(trade_permission.get("allow_short", bias == "ALLOW_SHORT_OR_RISK_OFF" and scenario == "Bearish")),
        "allow_new_position": bool(trade_permission.get("allow_new_position", side in {"LONG", "SHORT"})),
        "risk_level": str(trade_permission.get("risk_level", "normal" if side in {"LONG", "SHORT"} else "blocked")),
        "reasons": research.get("scores", {}).get("positives", []) + research.get("scores", {}).get("risks", []),
        "research_decision_mode": RESEARCH_DECISION_MODE,
        "trading_execution_enabled_by_this_module": TRADING_EXECUTION_ENABLED_BY_THIS_MODULE,
        "order_routing_enabled_by_this_module": ORDER_ROUTING_ENABLED_BY_THIS_MODULE,
    }
    atomic_write_json(RESEARCH_DECISION_PATH, decision)
    log_event("research_decision_created", {"research_bias": bias})
    return decision


def main() -> None:
    decision = run_research_decision()
    print(f"Research decision: {decision['research_bias']}")


if __name__ == "__main__":
    main()
