from __future__ import annotations

from pathlib import Path

from crypto_ai_system.ops.v5_daily_operation import run_v5_daily_operation


def test_step179_v5_daily_operation_runs_full_shadow_flow(tmp_path: Path) -> None:
    result = run_v5_daily_operation(data_dir=tmp_path / "data", storage_dir=tmp_path / "storage", mode="shadow", write_output=True)
    assert result["status"] == "STEP179_V5_DAILY_OPERATION_OK"
    assert result["hot_path_status"] == "HOT_PATH_COMPLETED"
    assert result["cold_path_status"] == "CONSUMED"
    assert result["worker_written_events"] >= 5
    assert result["feedback_status"] == "FEEDBACK_EVALUATED"
    assert result["performance_count"] >= 1
    assert result["telegram_feedback_status"] == "TELEGRAM_FEEDBACK_DRY_RUN"
    assert result["readiness_status"] == "READY"
    assert result["cutover_status"] in {"READY_FOR_V5_CUTOVER", "READY_WITH_WARNINGS"}
    assert result["live_order_executed"] is False
    assert result["auto_live_apply"] is False
    for path in result["files"].values():
        assert Path(path).exists()


def test_step179_v5_daily_operation_keeps_hot_path_cold_path_separated(tmp_path: Path) -> None:
    result = run_v5_daily_operation(data_dir=tmp_path / "data", storage_dir=tmp_path / "storage", mode="shadow", write_output=True)
    assert result["worker_written_events"] > 0
    assert Path(result["files"]["event_bus"]).exists()
    assert Path(result["files"]["store_dir"]).exists()
    assert Path(result["files"]["feedback_report"]).exists()
    assert "Auto live" in Path(result["files"]["telegram_feedback_dry_run"]).read_text(encoding="utf-8")
