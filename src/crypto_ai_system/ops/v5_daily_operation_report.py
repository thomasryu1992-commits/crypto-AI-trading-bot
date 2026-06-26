from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping

from crypto_ai_system.ops.v5_venue_control_status import build_v5_venue_control_status
from crypto_ai_system.ops.v5_venue_control_incident_automation import build_v5_venue_control_incident_status


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def read_json(path: str | Path, default: Any = None) -> Any:
    p = Path(path)
    if not p.exists():
        return default
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return default


def write_json(path: str | Path, payload: Mapping[str, Any]) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(dict(payload), ensure_ascii=False, indent=2, sort_keys=True, default=str), encoding="utf-8")


def _read_jsonl(path: str | Path) -> list[dict[str, Any]]:
    p = Path(path)
    if not p.exists():
        return []
    rows: list[dict[str, Any]] = []
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except Exception:
            rows.append({"event_type": "invalid_jsonl", "payload": {"raw": line}})
    return rows


def _first_event(events: Iterable[Mapping[str, Any]], event_type: str) -> dict[str, Any] | None:
    for event in events:
        if event.get("event_type") == event_type:
            return dict(event)
    return None


def _payload(event: Mapping[str, Any] | None) -> dict[str, Any]:
    if not event:
        return {}
    payload = event.get("payload")
    return dict(payload) if isinstance(payload, Mapping) else {}


def _safe(value: Any, default: str = "UNKNOWN") -> Any:
    if value is None or value == "":
        return default
    return value


@dataclass(frozen=True)
class V5DailyOperationSummary:
    status: str
    hot_path_status: str
    parallel_gate_status: str
    parallel_gate_passed: bool
    parallel_gate_count: int
    selected_venue: str | None
    shadow_lifecycle_state: str
    shadow_status: str
    cold_path_status: str
    worker_written_events: int
    feedback_status: str
    performance_count: int
    candidate_count: int
    promotion_decision: str | None
    readiness_status: str
    cutover_status: str
    live_order_executed: bool
    auto_live_apply: bool
    telegram_real_send: bool
    safety_status: str
    generated_at_utc: str = field(default_factory=utc_now_iso)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def build_v5_daily_operation_summary(daily_result: Mapping[str, Any], *, event_bus_path: str | Path | None = None, root: str | Path | None = None) -> dict[str, Any]:
    files = dict(daily_result.get("files") or {})
    event_path = Path(event_bus_path or files.get("event_bus") or "data/events/hot_path_events.jsonl")
    inferred_root = Path(root) if root is not None else (event_path.parent.parent.parent if event_path.parent.parent.name == "data" else Path("."))
    events = _read_jsonl(event_path)
    parallel_payload = _payload(_first_event(events, "decision.parallel_gate_runner"))
    shadow_payload = _payload(_first_event(events, "order_lifecycle.shadow_result"))
    shadow_result = dict(shadow_payload.get("shadow_result") or {}) if isinstance(shadow_payload.get("shadow_result"), Mapping) else {}
    lifecycle = shadow_payload.get("lifecycle") or shadow_result.get("lifecycle") or []
    lifecycle_state = "UNKNOWN"
    if isinstance(lifecycle, list) and lifecycle:
        last = lifecycle[-1]
        if isinstance(last, Mapping):
            lifecycle_state = str(last.get("state") or last.get("to_state") or last.get("status") or "UNKNOWN")
        else:
            lifecycle_state = str(last)
    if shadow_result.get("lifecycle_state"):
        lifecycle_state = str(shadow_result.get("lifecycle_state"))
    live_order_executed = bool(daily_result.get("live_order_executed")) or bool(shadow_result.get("live_order_executed"))
    auto_live_apply = bool(daily_result.get("auto_live_apply"))
    telegram_real_send = False
    safety_status = "SAFE_DRY_RUN" if not live_order_executed and not auto_live_apply and not telegram_real_send else "REVIEW_REQUIRED"
    summary = V5DailyOperationSummary(
        status=str(daily_result.get("status") or "UNKNOWN"),
        hot_path_status=str(daily_result.get("hot_path_status") or "UNKNOWN"),
        parallel_gate_status=str(parallel_payload.get("status") or "UNKNOWN"),
        parallel_gate_passed=bool(parallel_payload.get("passed")),
        parallel_gate_count=len(parallel_payload.get("gate_results") or []),
        selected_venue=daily_result.get("selected_venue"),
        shadow_lifecycle_state=lifecycle_state,
        shadow_status=str(shadow_result.get("status") or "UNKNOWN"),
        cold_path_status=str(daily_result.get("cold_path_status") or "UNKNOWN"),
        worker_written_events=int(daily_result.get("worker_written_events") or 0),
        feedback_status=str(daily_result.get("feedback_status") or "UNKNOWN"),
        performance_count=int(daily_result.get("performance_count") or 0),
        candidate_count=int(daily_result.get("candidate_count") or 0),
        promotion_decision=daily_result.get("promotion_decision"),
        readiness_status=str(daily_result.get("readiness_status") or "UNKNOWN"),
        cutover_status=str(daily_result.get("cutover_status") or "UNKNOWN"),
        live_order_executed=live_order_executed,
        auto_live_apply=auto_live_apply,
        telegram_real_send=telegram_real_send,
        safety_status=safety_status,
    ).to_dict()
    venue_control = build_v5_venue_control_status(root=inferred_root, selected_venue=summary.get("selected_venue"), write_output=True)
    summary["event_count"] = len(events)
    summary["event_bus_path"] = str(event_path)
    summary["venue_control_status"] = venue_control.get("status")
    summary["disabled_venues"] = venue_control.get("disabled_venues", [])
    summary["enabled_venues"] = venue_control.get("enabled_venues", [])
    summary["selected_venue_disabled"] = venue_control.get("selected_venue_disabled", False)
    summary["venue_control_local_only"] = venue_control.get("local_control_only", True)
    summary["venue_control_updated_at"] = venue_control.get("venue_control_updated_at")
    venue_incident = build_v5_venue_control_incident_status(root=inferred_root, selected_venue=summary.get("selected_venue"), write_output=True)
    summary["venue_control_incident_status"] = venue_incident.get("status")
    summary["venue_control_incident_severity"] = venue_incident.get("severity")
    summary["venue_control_incident_count"] = venue_incident.get("incident_count")
    summary["venue_control_recovery_required"] = venue_incident.get("recovery_required")
    summary["venue_control_recovery_plan_linked"] = venue_incident.get("recovery_plan_linked")
    return summary


def render_v5_daily_operation_report(summary: Mapping[str, Any], daily_result: Mapping[str, Any] | None = None) -> str:
    daily_result = dict(daily_result or {})
    lines = [
        "# v5 Daily Operation Report",
        "",
        f"Generated UTC: {summary.get('generated_at_utc')}",
        f"Overall Status: {summary.get('status')}",
        f"Safety Status: {summary.get('safety_status')}",
        "",
        "## 1. Hot Path",
        f"- Hot Path Status: {summary.get('hot_path_status')}",
        f"- Selected Venue: {_safe(summary.get('selected_venue'))}",
        f"- Live Order Executed: {summary.get('live_order_executed')}",
        "",
        "## 2. Parallel Gate Result",
        f"- Parallel Gate Status: {summary.get('parallel_gate_status')}",
        f"- Parallel Gate Passed: {summary.get('parallel_gate_passed')}",
        f"- Parallel Gate Count: {summary.get('parallel_gate_count')}",
        "",
        "## 3. Venue Control",
        f"- Venue Control Status: {summary.get('venue_control_status')}",
        f"- Disabled Venues: {', '.join(summary.get('disabled_venues') or []) or 'None'}",
        f"- Enabled Venues: {', '.join(summary.get('enabled_venues') or []) or 'None'}",
        f"- Selected Venue Disabled: {summary.get('selected_venue_disabled')}",
        f"- Local Control Only: {summary.get('venue_control_local_only')}",
        "",
        "## 3.1 Venue Control Incident Automation",
        f"- Incident Status: {summary.get('venue_control_incident_status')}",
        f"- Severity: {summary.get('venue_control_incident_severity')}",
        f"- Incident Count: {summary.get('venue_control_incident_count')}",
        f"- Recovery Required: {summary.get('venue_control_recovery_required')}",
        f"- Recovery Plan Linked: {summary.get('venue_control_recovery_plan_linked')}",
        "",
        "## 4. Shadow Lifecycle",
        f"- Shadow Status: {summary.get('shadow_status')}",
        f"- Lifecycle State: {summary.get('shadow_lifecycle_state')}",
        "",
        "## 5. Cold Path Worker",
        f"- Cold Path Status: {summary.get('cold_path_status')}",
        f"- Store Write Count: {summary.get('worker_written_events')}",
        f"- Event Count: {summary.get('event_count')}",
        "",
        "## 6. Feedback Summary",
        f"- Feedback Status: {summary.get('feedback_status')}",
        f"- Strategy Performance Count: {summary.get('performance_count')}",
        f"- Candidate Count: {summary.get('candidate_count')}",
        f"- Promotion Decision: {_safe(summary.get('promotion_decision'))}",
        "",
        "## 7. Production Readiness",
        f"- Readiness Status: {summary.get('readiness_status')}",
        f"- Cutover Checklist Status: {summary.get('cutover_status')}",
        "",
        "## 8. Live Safety Boundary",
        f"- Live Order Executed: {summary.get('live_order_executed')}",
        f"- Auto Live Apply: {summary.get('auto_live_apply')}",
        f"- Telegram Real Send: {summary.get('telegram_real_send')}",
        "",
        "Files:",
    ]
    for k, v in sorted(dict(daily_result.get("files") or {}).items()):
        lines.append(f"- {k}: `{v}`")
    lines.append("")
    lines.append("Operational rule: Step180 remains dry-run/shadow oriented; it does not enable live orders or automatic live strategy changes.")
    return "\n".join(lines)


def write_v5_daily_operation_report(path: str | Path, summary: Mapping[str, Any], daily_result: Mapping[str, Any] | None = None) -> str:
    text = render_v5_daily_operation_report(summary, daily_result)
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return text


def write_v5_daily_operation_summary(path: str | Path, summary: Mapping[str, Any]) -> None:
    write_json(path, summary)
