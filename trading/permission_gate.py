from __future__ import annotations

from typing import Any, Mapping

try:
    from crypto_ai_system.trading.permission_gate import (
        evaluate_trade_permission,
        trading_signal_payload_from_research_signal,
    )
except Exception:  # pragma: no cover - defensive fallback for legacy path issues
    evaluate_trade_permission = None  # type: ignore
    trading_signal_payload_from_research_signal = None  # type: ignore


def signal_payload_from_research_signal(payload: Mapping[str, Any] | None) -> dict[str, Any]:
    if trading_signal_payload_from_research_signal is None:
        return {
            'signal': 'NONE',
            'confidence': 0,
            'reasons': ['permission_gate_import_failed'],
            'permission_gate_applied': False,
            'allow_new_position': False,
            'risk_level': 'blocked',
            'position_size_multiplier': 0.0,
        }
    return trading_signal_payload_from_research_signal(payload)
