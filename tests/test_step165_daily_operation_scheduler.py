from __future__ import annotations

from pathlib import Path

from notify.telegram_dry_run import build_dry_run_delivery_result, deliver_daily_telegram_report, normalize_delivery_mode
from scheduler.daily_operation_flow import ensure_market_snapshot_from_research
from scheduler.daily_scheduler import build_scheduler_health, build_scheduler_plan, write_scheduler_plan


def test_step165_telegram_dry_run_delivery_writes_preview(tmp_path: Path) -> None:
    storage = tmp_path / "storage"
    storage.mkdir()
    (storage / "telegram_daily_report_message.txt").write_text("BTC Daily Report\nRisk Level: reduced", encoding="utf-8")
    result = deliver_daily_telegram_report(storage_dir=storage, mode="dry_run")
    assert result["ok"] is True
    assert result["status"] == "DRY_RUN_READY"
    assert result["sent"] is False
    assert (storage / "latest" / "telegram_delivery_latest.json").exists()


def test_step165_delivery_mode_defaults_safe(monkeypatch) -> None:
    monkeypatch.delenv("TELEGRAM_DELIVERY_MODE", raising=False)
    monkeypatch.delenv("TELEGRAM_DRY_RUN", raising=False)
    assert normalize_delivery_mode() == "dry_run"
    monkeypatch.setenv("TELEGRAM_DELIVERY_MODE", "send")
    assert normalize_delivery_mode() == "send"


def test_step165_scheduler_plan_contains_daily_command(tmp_path: Path) -> None:
    plan = build_scheduler_plan(project_root=tmp_path, daily_time="08:30", enabled=False)
    assert plan["cadence"] == "daily"
    assert plan["daily_time"] == "08:30"
    assert "run_step165_daily_operation.py" in plan["command"]
    assert plan["enabled"] is False


def test_step165_scheduler_health_checks_outputs(tmp_path: Path) -> None:
    storage = tmp_path / "storage"
    required_files = [
        "latest/research_signal.json",
        "latest/trading_cycle_result.json",
        "latest/permission_gate_audit_latest.json",
        "latest/paper_risk_level_report.json",
        "latest/telegram_delivery_latest.json",
        "latest/daily_operation_result.json",
        "telegram_daily_report_message.txt",
    ]
    for rel in required_files:
        path = storage / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("{}", encoding="utf-8")
    result = build_scheduler_health(storage_dir=storage, operation_result={"status": "OK", "steps": []})
    assert result["status"] == "HEALTHY"
    assert result["missing_outputs"] == []


def test_step165_market_snapshot_bridge_from_research_signal(tmp_path: Path) -> None:
    storage = tmp_path / "storage"
    latest = storage / "latest"
    latest.mkdir(parents=True)
    (latest / "research_signal.json").write_text(
        '{"signal_id":"sig1","symbol":"BTC-PERP","entry_side":"LONG","entry_allowed":true,"snapshot":{"close":100000,"timestamp":"2026-06-25T00:00:00+00:00","data_source":"unit"}}',
        encoding="utf-8",
    )
    snapshot = ensure_market_snapshot_from_research(storage)
    assert snapshot["last_close"] == 100000.0
    assert snapshot["research_signal_id"] == "sig1"
    assert (latest / "market_snapshot.json").exists()
