from __future__ import annotations

from config.settings import MARKET_SNAPSHOT_PATH, RESEARCH_RESULT_PATH, RESEARCH_SIGNAL_PATH, USE_RESEARCH_SIGNAL_GATE
from core.json_io import read_json
from trading.permission_gate import signal_payload_from_research_signal


def _legacy_signal_from_research() -> dict:
    snapshot = read_json(MARKET_SNAPSHOT_PATH, {})
    research = read_json(RESEARCH_RESULT_PATH, {})

    signal = "NONE"
    confidence = 0
    reasons = []

    trend = snapshot.get("trend_bias")
    scenario = research.get("scenario")
    timing = research.get("signal_timing")

    if snapshot.get("is_synthetic") or snapshot.get("is_fallback"):
        return {
            "signal": "NONE",
            "confidence": 0,
            "reasons": ["synthetic_or_fallback_data_no_signal"],
            "permission_gate_applied": False,
            "allow_new_position": False,
            "risk_level": "blocked",
            "position_size_multiplier": 0.0,
        }

    if trend == "bullish" and scenario in {"Bullish", "Constructive"} and timing in {"Early", "Confirmed"}:
        signal = "LONG"
        confidence = 65
        reasons.append("trend_and_research_aligned_long")
    elif trend == "bearish" and scenario == "Bearish":
        signal = "SHORT"
        confidence = 60
        reasons.append("trend_and_research_aligned_short")

    return {
        "signal": signal,
        "confidence": confidence,
        "reasons": reasons,
        "permission_gate_applied": False,
        "allow_new_position": signal in {"LONG", "SHORT"},
        "risk_level": "normal" if signal in {"LONG", "SHORT"} else "blocked",
        "position_size_multiplier": 1.0 if signal in {"LONG", "SHORT"} else 0.0,
    }


def generate_trading_signal() -> dict:
    """Generate the final Trading Bot signal.

    Step163 makes ResearchSignal v2 trade_permission the first-class gate.
    If a current research_signal.json exists, its allow_long/allow_short,
    allow_new_position, and risk_level fields override legacy scenario logic.
    Legacy logic remains as a fallback for older Step1~Step150 flows.
    """
    if USE_RESEARCH_SIGNAL_GATE:
        research_signal = read_json(RESEARCH_SIGNAL_PATH, {})
        if isinstance(research_signal, dict) and (research_signal.get("trade_permission") or research_signal.get("entry_side")):
            payload = signal_payload_from_research_signal(research_signal)
            payload.setdefault("source", "research_signal_v2")
            return payload
    return _legacy_signal_from_research()
