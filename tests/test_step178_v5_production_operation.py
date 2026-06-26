from __future__ import annotations

import json
from pathlib import Path

from crypto_ai_system.feedback.strategy_version_registry import StrategyVersionRecord, StrategyVersionRegistry
from crypto_ai_system.ops.v5_production_cutover import build_v5_production_cutover_checklist
from crypto_ai_system.ops.v5_production_readiness import run_v5_production_readiness_check


def seed_feedback(data_dir: Path, *, approved: bool = True) -> None:
    feedback = data_dir / "feedback"
    feedback.mkdir(parents=True, exist_ok=True)
    status = "approved_live" if approved else "paper_test"
    StrategyVersionRegistry(feedback / "strategy_version_registry.json").register(
        StrategyVersionRecord(strategy_id="LONG_MAIN", strategy_version="v1.0.0", status=status)
    )
    (feedback / "daily_strategy_feedback_report.md").write_text("# Daily Strategy Feedback\n\nOK\n", encoding="utf-8")
    (feedback / "telegram_feedback_dry_run.json").write_text(json.dumps({"sent": False, "status": "DRY_RUN_READY"}), encoding="utf-8")


def test_step178_v5_readiness_requires_approved_live_strategy(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    storage_dir = tmp_path / "storage"
    seed_feedback(data_dir, approved=False)
    result = run_v5_production_readiness_check(data_dir=data_dir, storage_dir=storage_dir, write_output=True)
    assert result["ready"] is False
    assert any(item["name"] == "approved_live_strategy_version" for item in result["required_failures"])
    assert result["live_order_executed"] is False


def test_step178_v5_readiness_passes_with_v5_health_components(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    storage_dir = tmp_path / "storage"
    seed_feedback(data_dir, approved=True)
    result = run_v5_production_readiness_check(data_dir=data_dir, storage_dir=storage_dir, write_output=True)
    assert result["ready"] is True
    names = {c["name"] for c in result["checks"]}
    assert "event_bus_health" in names
    assert "cold_path_store_writer_worker" in names
    assert "parallel_gate_health" in names
    assert "shadow_lifecycle_health" in names
    assert "standx_auth_health" in names
    assert result["auto_live_apply"] is False


def test_step178_v5_cutover_blocks_live_flags(tmp_path: Path, monkeypatch) -> None:
    data_dir = tmp_path / "data"
    storage_dir = tmp_path / "storage"
    seed_feedback(data_dir, approved=True)
    monkeypatch.setenv("LIVE_TRADING_ENABLED", "true")
    result = build_v5_production_cutover_checklist(data_dir=data_dir, storage_dir=storage_dir, write_output=True)
    assert result["ready"] is False
    assert any(item["name"] == "live_trading_still_disabled" for item in result["required_failures"])
    assert result["live_order_executed"] is False


def test_step178_v5_cutover_ready_when_all_required_checks_pass(tmp_path: Path, monkeypatch) -> None:
    data_dir = tmp_path / "data"
    storage_dir = tmp_path / "storage"
    seed_feedback(data_dir, approved=True)
    monkeypatch.setenv("LIVE_TRADING_ENABLED", "false")
    monkeypatch.setenv("ENABLE_LIVE_ADAPTERS", "false")
    result = build_v5_production_cutover_checklist(data_dir=data_dir, storage_dir=storage_dir, write_output=True)
    assert result["ready"] is True
    assert result["status"] in {"READY_FOR_V5_CUTOVER", "READY_WITH_WARNINGS"}
    assert result["auto_live_apply"] is False
