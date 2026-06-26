from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from crypto_ai_system.notify.v5_telegram_summary import write_v5_telegram_daily_dry_run
from crypto_ai_system.ops.v5_daily_operation import run_v5_daily_operation
from crypto_ai_system.ops.v5_daily_operation_report import (
    build_v5_daily_operation_summary,
    write_v5_daily_operation_report,
    write_v5_daily_operation_summary,
)


def run_v5_daily_operation_with_report(
    *,
    data_dir: str | Path = "data",
    storage_dir: str | Path = "storage",
    mode: str = "shadow",
    write_output: bool = True,
) -> dict[str, Any]:
    data_path = Path(data_dir)
    storage_path = Path(storage_dir)
    latest_dir = storage_path / "latest"
    report_dir = data_path / "reports"
    telegram_dir = data_path / "telegram"
    latest_dir.mkdir(parents=True, exist_ok=True)
    report_dir.mkdir(parents=True, exist_ok=True)
    telegram_dir.mkdir(parents=True, exist_ok=True)

    daily_result = run_v5_daily_operation(data_dir=data_path, storage_dir=storage_path, mode=mode, write_output=True)
    summary = build_v5_daily_operation_summary(daily_result)
    report_path = report_dir / "v5_daily_operation_report.md"
    summary_path = latest_dir / "v5_daily_operation_summary.json"
    telegram_path = telegram_dir / "v5_daily_operation_telegram_dry_run.json"
    report_text = write_v5_daily_operation_report(report_path, summary, daily_result)
    write_v5_daily_operation_summary(summary_path, summary)
    telegram = write_v5_telegram_daily_dry_run(telegram_path, summary)

    result = {
        "status": "STEP180_V5_DAILY_REPORT_TELEGRAM_OK" if daily_result.get("status") == "STEP179_V5_DAILY_OPERATION_OK" and telegram.get("status") == "V5_TELEGRAM_DAILY_SUMMARY_DRY_RUN" else "STEP180_V5_DAILY_REPORT_TELEGRAM_NOT_READY",
        "daily_operation_status": daily_result.get("status"),
        "summary_status": summary.get("status"),
        "telegram_status": telegram.get("status"),
        "report_contains_required_sections": all(
            phrase in report_text
            for phrase in [
                "Hot Path",
                "Parallel Gate Result",
                "Venue Control",
                "Shadow Lifecycle",
                "Cold Path Worker",
                "Feedback Summary",
                "Production Readiness",
                "Live Safety Boundary",
            ]
        ),
        "telegram_real_send": bool(telegram.get("sent")),
        "live_order_executed": bool(summary.get("live_order_executed")),
        "auto_live_apply": bool(summary.get("auto_live_apply")),
        "files": {
            "daily_result": str(latest_dir / "v5_daily_operation_result.json"),
            "summary": str(summary_path),
            "report": str(report_path),
            "telegram_dry_run": str(telegram_path),
        },
        "summary": summary,
    }
    if write_output:
        (latest_dir / "v5_daily_operation_report_result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True, default=str), encoding="utf-8")
    return result
