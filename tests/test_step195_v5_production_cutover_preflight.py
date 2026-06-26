from __future__ import annotations

from pathlib import Path

from src.crypto_ai_system.package_audit import run_production_cutover_preflight
from src.crypto_ai_system.package_audit.production_cutover_preflight import DEFAULT_CUTOVER_CONFIRMATION_PHRASE


def test_step195_dry_run_preflight_is_ready_but_cutover_not_allowed(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    result = run_production_cutover_preflight(
        root,
        mode="dry_run",
        release_zip=tmp_path / "release.zip",
        run_release_smoke=False,
        run_safety_regression=False,
    )
    assert result.status == "STEP195_PRODUCTION_CUTOVER_PREFLIGHT_DRY_RUN_OK"
    assert result.cutover_allowed is False
    assert result.release_zip_created is True
    assert result.runtime_config_status == "STEP193_RUNTIME_CONFIG_VALIDATION_OK"
    assert result.secrets_policy_status == "STEP194_SECRETS_POLICY_VALIDATION_OK"
    assert result.live_order_executed is False
    assert result.telegram_real_send is False


def test_step195_production_mode_fails_closed_without_local_inputs_and_ack(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    result = run_production_cutover_preflight(
        root,
        mode="production",
        release_zip=tmp_path / "release.zip",
        run_release_smoke=False,
        run_safety_regression=False,
    )
    assert result.status == "STEP195_PRODUCTION_CUTOVER_PREFLIGHT_BLOCKED"
    assert result.cutover_allowed is False
    assert result.blocking_failure_count >= 1
    names = {check["name"] for check in result.blocking_failures}
    assert "local_production_inputs_present" in names
    assert "manual_production_acknowledgement" in names
    assert "production_confirmation_phrase" in names


def test_step195_confirmation_phrase_alone_is_not_enough_for_cutover(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    result = run_production_cutover_preflight(
        root,
        mode="production",
        release_zip=tmp_path / "release.zip",
        production_acknowledged=True,
        confirmation_phrase=DEFAULT_CUTOVER_CONFIRMATION_PHRASE,
        run_release_smoke=False,
        run_safety_regression=False,
    )
    assert result.production_acknowledged is True
    assert result.confirmation_phrase_matched is True
    assert result.cutover_allowed is False
    assert any(check["name"] == "local_production_inputs_present" for check in result.blocking_failures)
