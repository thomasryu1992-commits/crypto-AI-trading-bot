from __future__ import annotations

from pathlib import Path

from crypto_ai_system.notify.v5_telegram_summary import build_v5_telegram_daily_summary
from crypto_ai_system.ops.v5_daily_operation_with_report import run_v5_daily_operation_with_report


def test_step180_builds_daily_report_and_telegram_dry_run(tmp_path: Path) -> None:
    result = run_v5_daily_operation_with_report(data_dir=tmp_path / "data", storage_dir=tmp_path / "storage", mode="shadow", write_output=True)
    assert result["status"] == "STEP180_V5_DAILY_REPORT_TELEGRAM_OK"
    assert result["daily_operation_status"] == "STEP179_V5_DAILY_OPERATION_OK"
    assert result["telegram_status"] == "V5_TELEGRAM_DAILY_SUMMARY_DRY_RUN"
    assert result["report_contains_required_sections"] is True
    assert result["live_order_executed"] is False
    assert result["telegram_real_send"] is False
    assert result["auto_live_apply"] is False
    for path in result["files"].values():
        assert Path(path).exists()


def test_step180_report_contains_required_operational_sections(tmp_path: Path) -> None:
    result = run_v5_daily_operation_with_report(data_dir=tmp_path / "data", storage_dir=tmp_path / "storage", mode="shadow", write_output=True)
    report_text = Path(result["files"]["report"]).read_text(encoding="utf-8")
    for phrase in [
        "Hot Path",
        "Parallel Gate Result",
        "Shadow Lifecycle",
        "Cold Path Worker",
        "Feedback Summary",
        "Production Readiness",
        "Live Safety Boundary",
    ]:
        assert phrase in report_text


def test_step180_telegram_message_summarizes_v5_operation() -> None:
    message = build_v5_telegram_daily_summary(
        {
            "status": "STEP179_V5_DAILY_OPERATION_OK",
            "safety_status": "SAFE_DRY_RUN",
            "hot_path_status": "HOT_PATH_COMPLETED",
            "parallel_gate_status": "PARALLEL_GATES_PASSED",
            "parallel_gate_count": 5,
            "selected_venue": "hyperliquid",
            "shadow_status": "SHADOW_RECONCILED",
            "shadow_lifecycle_state": "RECONCILED",
            "cold_path_status": "CONSUMED",
            "worker_written_events": 7,
            "feedback_status": "FEEDBACK_EVALUATED",
            "candidate_count": 1,
            "promotion_decision": "approved_live",
            "readiness_status": "READY",
            "cutover_status": "READY_FOR_V5_CUTOVER",
            "live_order_executed": False,
            "auto_live_apply": False,
            "telegram_real_send": False,
        }
    )
    assert "[v5 Daily Operation]" in message
    assert "[Hot Path]" in message
    assert "[Shadow Execution]" in message
    assert "[Safety Boundary]" in message
    assert "Live Order: False" in message
