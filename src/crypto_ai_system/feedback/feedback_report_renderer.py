from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping


def render_feedback_report(report: Mapping[str, Any], candidates: list[Mapping[str, Any]] | None = None, promotions: list[Mapping[str, Any]] | None = None) -> str:
    candidates = candidates or []
    promotions = promotions or []
    lines = ["# Daily Strategy Feedback", "", f"Status: {report.get('status', 'UNKNOWN')}", f"Strategies: {report.get('performance_count', 0)}", f"Labels: {report.get('label_count', 0)}", ""]
    lines.append("## Strategy Performance")
    for perf in report.get("performances") or []:
        lines.extend([
            f"### {perf.get('strategy_id')} {perf.get('strategy_version')} {perf.get('side')}",
            f"- Observations: {perf.get('observation_count')}",
            f"- Executed: {perf.get('executed_count')}",
            f"- Blocked: {perf.get('blocked_count')}",
            f"- Expectancy: {float(perf.get('expectancy') or 0):.3f}R",
            f"- Profit Factor: {float(perf.get('profit_factor') or 0):.3f}",
            f"- Max Drawdown: {float(perf.get('max_drawdown_r') or 0):.3f}R",
            f"- Candidate Action: {perf.get('candidate_action')}",
            "",
        ])
    lines.append("## Strategy Candidates")
    if candidates:
        for c in candidates:
            lines.append(f"- {c.get('candidate_id')} → {c.get('status')} / auto_live_apply={c.get('auto_live_apply')}")
    else:
        lines.append("- No candidates")
    lines.append("")
    lines.append("## Promotion Decisions")
    if promotions:
        for p in promotions:
            lines.append(f"- {p.get('strategy_id')} {p.get('strategy_version')}: {p.get('decision')} / approved_live={p.get('approved_live')}")
    else:
        lines.append("- No promotion decisions")
    lines.append("")
    lines.append("Safety: strategy updates are never auto-applied to live.")
    return "\n".join(lines)


def write_feedback_report(path: str | Path, report: Mapping[str, Any], candidates: list[Mapping[str, Any]] | None = None, promotions: list[Mapping[str, Any]] | None = None) -> str:
    text = render_feedback_report(report, candidates, promotions)
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return text
