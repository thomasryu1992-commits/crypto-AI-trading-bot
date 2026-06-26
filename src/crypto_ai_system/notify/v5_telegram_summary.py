from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping


def build_v5_telegram_daily_summary(summary: Mapping[str, Any]) -> str:
    lines = [
        "[v5 Daily Operation]",
        f"Status: {summary.get('status')}",
        f"Safety: {summary.get('safety_status')}",
        "",
        "[Hot Path]",
        f"Status: {summary.get('hot_path_status')}",
        f"Parallel Gates: {summary.get('parallel_gate_status')} ({summary.get('parallel_gate_count')} gates)",
        f"Selected Venue: {summary.get('selected_venue') or 'N/A'}",
        "",
        "[Venue Control]",
        f"Status: {summary.get('venue_control_status') or 'UNKNOWN'}",
        f"Disabled: {', '.join(summary.get('disabled_venues') or []) or 'None'}",
        f"Selected Disabled: {summary.get('selected_venue_disabled')}",
        f"Incident: {summary.get('venue_control_incident_status') or 'UNKNOWN'} / {summary.get('venue_control_incident_severity') or 'none'}",
        f"Recovery Required: {summary.get('venue_control_recovery_required')}",
        "",
        "[Shadow Execution]",
        f"Shadow Status: {summary.get('shadow_status')}",
        f"Lifecycle: {summary.get('shadow_lifecycle_state')}",
        "",
        "[Cold Path]",
        f"Worker: {summary.get('cold_path_status')}",
        f"Store Writes: {summary.get('worker_written_events')}",
        "",
        "[Feedback]",
        f"Status: {summary.get('feedback_status')}",
        f"Candidates: {summary.get('candidate_count')}",
        f"Promotion: {summary.get('promotion_decision') or 'N/A'}",
        "",
        "[Production Readiness]",
        f"Readiness: {summary.get('readiness_status')}",
        f"Cutover: {summary.get('cutover_status')}",
        "",
        "[Safety Boundary]",
        f"Live Order: {summary.get('live_order_executed')}",
        f"Auto Live Apply: {summary.get('auto_live_apply')}",
        f"Telegram Real Send: {summary.get('telegram_real_send')}",
    ]
    return "\n".join(lines)


def write_v5_telegram_daily_dry_run(path: str | Path, summary: Mapping[str, Any]) -> dict[str, Any]:
    message = build_v5_telegram_daily_summary(summary)
    result = {
        "status": "V5_TELEGRAM_DAILY_SUMMARY_DRY_RUN",
        "sent": False,
        "delivery_mode": "dry_run",
        "message": message,
        "safety_status": summary.get("safety_status"),
    }
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
    return result
