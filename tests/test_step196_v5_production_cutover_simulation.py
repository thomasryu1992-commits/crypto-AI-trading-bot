from __future__ import annotations

from pathlib import Path

from src.crypto_ai_system.package_audit.production_cutover_simulation import (
    create_production_cutover_simulation_fixture,
    cleanup_production_cutover_simulation_fixture,
    run_production_cutover_simulation,
)


def test_step196_simulation_reaches_preflight_ready_without_live_cutover(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    result = run_production_cutover_simulation(
        root,
        fixture_parent=tmp_path,
        cleanup_fixture=True,
        run_release_smoke=False,
        run_safety_regression=False,
    )
    assert result.status == "STEP196_PRODUCTION_CUTOVER_SIMULATION_READY"
    assert result.preflight_status == "STEP195_PRODUCTION_CUTOVER_PREFLIGHT_READY"
    assert result.preflight_cutover_allowed is True
    assert result.simulation_ready is True
    assert result.actual_cutover_executed is False
    assert result.actual_live_mode_enabled is False
    assert result.cutover_not_applied is True
    assert result.placeholder_credentials_used is True
    assert result.real_secrets_present is False
    assert result.local_only_fixture_created is True
    assert result.live_order_executed is False
    assert result.real_adapter_call_performed is False
    assert result.telegram_real_send is False
    assert result.auto_live_apply is False


def test_step196_fixture_creates_required_local_only_inputs_and_can_cleanup(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    fixture = create_production_cutover_simulation_fixture(root, fixture_parent=tmp_path)
    project = Path(fixture.project_root)
    for rel in fixture.created_local_only_files:
        assert (project / rel).exists(), rel
    assert (project / ".env").read_text(encoding="utf-8").count("LIVE_TRADING_ENABLED=false") == 1
    assert "placeholder" in (project / "secrets/telegram_bot_token.txt").read_text(encoding="utf-8")
    cleanup_production_cutover_simulation_fixture(fixture)
    assert not Path(fixture.fixture_root).exists()
    assert fixture.cleanup_performed is True


def test_step196_wrong_confirmation_blocks_simulation(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    result = run_production_cutover_simulation(
        root,
        fixture_parent=tmp_path,
        cleanup_fixture=True,
        run_release_smoke=False,
        run_safety_regression=False,
        confirmation_phrase="WRONG_PHRASE",
    )
    assert result.status == "STEP196_PRODUCTION_CUTOVER_SIMULATION_BLOCKED"
    assert result.preflight_cutover_allowed is False
    assert result.simulation_ready is False
    assert result.actual_cutover_executed is False
