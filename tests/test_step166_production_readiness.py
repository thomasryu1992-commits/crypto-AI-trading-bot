from __future__ import annotations

from pathlib import Path

from scheduler.production_readiness import (
    build_failure_alert_payload,
    check_required_outputs,
    check_telegram_message_quality,
    run_production_readiness_check,
)


def _write_required_outputs(storage: Path, message: str | None = None) -> None:
    latest = storage / "latest"
    latest.mkdir(parents=True, exist_ok=True)
    for rel in [
        "latest/research_signal.json",
        "latest/trading_cycle_result.json",
        "latest/permission_gate_audit_latest.json",
        "latest/paper_risk_level_report.json",
        "latest/telegram_delivery_latest.json",
        "latest/scheduler_health_result.json",
        "latest/daily_operation_result.json",
    ]:
        path = storage / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = '{"status":"HEALTHY"}' if rel == "latest/scheduler_health_result.json" else '{"status":"OK"}'
        path.write_text(payload, encoding="utf-8")
    (storage / "telegram_daily_report_message.txt").write_text(
        message or "Crypto AI Daily Report\n[Trade Permission]\nRisk Level: normal\nAllow New Position: Yes\nPaper Risk Report: ready\nScheduler Health: healthy\n",
        encoding="utf-8",
    )


def test_step166_required_output_check_ready(tmp_path: Path) -> None:
    storage = tmp_path / "storage"
    _write_required_outputs(storage)
    result = check_required_outputs(storage_dir=storage, max_age_minutes=9999)
    assert result["status"] == "OK"
    assert result["missing_outputs"] == []


def test_step166_telegram_quality_warns_on_missing_sections(tmp_path: Path) -> None:
    storage = tmp_path / "storage"
    storage.mkdir()
    (storage / "telegram_daily_report_message.txt").write_text("too short", encoding="utf-8")
    result = check_telegram_message_quality(storage_dir=storage, min_length=40)
    assert result["status"] == "WARN"
    assert "message_too_short" in result["issues"]


def test_step166_production_readiness_ready(tmp_path: Path) -> None:
    storage = tmp_path / "storage"
    _write_required_outputs(storage)
    result = run_production_readiness_check(storage_dir=storage, operation_result={"status": "OK", "steps": []})
    assert result["status"] == "READY"
    assert result["failure_alert_payload"]["alert_required"] is False
    assert (storage / "latest" / "production_readiness_result.json").exists()


def test_step166_failure_alert_on_missing_output(tmp_path: Path) -> None:
    storage = tmp_path / "storage"
    storage.mkdir()
    (storage / "telegram_daily_report_message.txt").write_text("Crypto AI Daily Report\n[Trade Permission]\nRisk Level: blocked", encoding="utf-8")
    result = run_production_readiness_check(storage_dir=storage, operation_result={"status": "FAILED", "steps": []})
    assert result["status"] == "FAILED"
    assert result["failure_alert_payload"]["alert_required"] is True
    assert result["recovery_plan"]["status"] == "ACTION_REQUIRED"
