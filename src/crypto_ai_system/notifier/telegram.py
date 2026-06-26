from __future__ import annotations

import os
from typing import Dict, Any


def _fmt(value: Any, default: str = '-') -> str:
    if value is None:
        return default
    if isinstance(value, str) and not value.strip():
        return default
    return str(value)


def _join(values: Any) -> str:
    if not values:
        return '-'
    if isinstance(values, list):
        return ', '.join(str(x) for x in values[:5]) if values else '-'
    return str(values)


def build_telegram_message(summary: str, trade_plan: Dict[str, Any] | None = None, trade_decision: Dict[str, Any] | None = None) -> str:
    text = summary.strip()
    decision_signal = {}
    if isinstance(trade_decision, dict):
        decision_signal = trade_decision.get('signal', {}) if isinstance(trade_decision.get('signal'), dict) else trade_decision.get('trading_signal', {})
        if not isinstance(decision_signal, dict):
            decision_signal = {}
    if trade_plan:
        text += '\n\nTrade Candidate:'
        text += f"\nSide: {trade_plan.get('side')}"
        text += f"\nEntry: {trade_plan.get('entry_reference')}"
        text += f"\nSL: {trade_plan.get('initial_stop')}"
        text += f"\nTP1: {trade_plan.get('tp1')}"
        text += f"\nTP2: {trade_plan.get('tp2')}"
        text += f"\nRisk Level: {_fmt(trade_plan.get('risk_level'))}"
        text += f"\nPosition Size Multiplier: {_fmt(trade_plan.get('position_size_multiplier'))}"
        text += f"\nPermission Gate: {_fmt(trade_plan.get('permission_gate_applied'))}"
        text += f"\nResearch Signal ID: {_fmt(trade_plan.get('research_signal_id'))}"
    if decision_signal or (isinstance(trade_decision, dict) and not trade_plan):
        text += '\n\nTrade Permission:'
        text += f"\nAllow New Position: {_fmt(decision_signal.get('allow_new_position'))}"
        text += f"\nRisk Level: {_fmt(decision_signal.get('risk_level'))}"
        text += f"\nPosition Size Multiplier: {_fmt(decision_signal.get('position_size_multiplier'))}"
        text += f"\nBlock Reasons: {_join(decision_signal.get('block_reasons'))}"
        text += f"\nRisk Warnings: {_join(decision_signal.get('risk_warnings'))}"
    return text


def send_telegram_message(message: str) -> Dict[str, Any]:
    # Safe default: no network send unless explicitly configured by user scripts.
    token = os.getenv('TELEGRAM_BOT_TOKEN')
    chat_id = os.getenv('TELEGRAM_CHAT_ID')
    if not token or not chat_id:
        return {'sent': False, 'reason': 'TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID not configured', 'preview': message[:500]}
    return {'sent': False, 'reason': 'network sending disabled in packaged template', 'preview': message[:500]}
