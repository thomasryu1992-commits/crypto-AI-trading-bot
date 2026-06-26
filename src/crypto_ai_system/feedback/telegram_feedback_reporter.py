from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping

from .feedback_report_renderer import render_feedback_report


def build_telegram_feedback_message(report: Mapping[str, Any], candidates: list[Mapping[str, Any]] | None = None, promotions: list[Mapping[str, Any]] | None = None) -> str:
    candidates = candidates or []
    promotions = promotions or []
    perf = list(report.get("performances") or [])
    lines = ["[Daily Strategy Feedback]", f"Strategies: {len(perf)}", f"Labels: {report.get('label_count', 0)}"]
    for row in perf[:5]:
        lines.append(f"- {row.get('strategy_id')} {row.get('strategy_version')}: Exp {float(row.get('expectancy') or 0):.2f}R / PF {float(row.get('profit_factor') or 0):.2f} / {row.get('candidate_action')}")
    lines.append(f"Candidates: {len(candidates)}")
    lines.append(f"Promotion decisions: {len(promotions)}")
    lines.append("Auto live changes: disabled")
    return "\n".join(lines)


def write_telegram_feedback_dry_run(path: str | Path, report: Mapping[str, Any], candidates: list[Mapping[str, Any]] | None = None, promotions: list[Mapping[str, Any]] | None = None) -> dict[str, Any]:
    message = build_telegram_feedback_message(report, candidates, promotions)
    result = {"status": "TELEGRAM_FEEDBACK_DRY_RUN", "sent": False, "message": message}
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
    return result
