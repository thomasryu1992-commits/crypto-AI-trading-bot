from __future__ import annotations

import json
from pathlib import Path

from src.crypto_ai_system.package_audit.production_cutover_final_gate import (
    evaluate_production_cutover_final_gate,
    validate_production_cutover_final_gate_result,
)
from src.crypto_ai_system.package_audit.production_cutover_lockbox import (
    DEFAULT_CUTOVER_CONFIRMATION_PHRASE,
    create_production_cutover_lockbox_artifact,
)


def test_step198_final_gate_ready_from_valid_lockbox(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    lockbox = create_production_cutover_lockbox_artifact(
        root,
        operator_id="step198_test_admin",
        operator_role="admin",
        release_zip=tmp_path / "release.zip",
        write_output=False,
    )
    lockbox_path = tmp_path / "lockbox.json"
    lockbox_path.write_text(json.dumps(lockbox.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")

    result = evaluate_production_cutover_final_gate(root, lockbox_path=lockbox_path, write_output=False)
    assert result.status == "STEP198_PRODUCTION_CUTOVER_FINAL_GATE_READY"
    assert result.final_gate_ready is True
    assert result.lockbox_validation_status == "STEP197_PRODUCTION_CUTOVER_LOCKBOX_VALIDATION_OK"
    assert result.lockbox_preflight_cutover_allowed is True
    assert result.lockbox_simulation_ready is True
    assert result.cutover_execution_allowed is False
    assert result.live_mode_enable_allowed is False
    assert result.actual_cutover_executed is False
    assert result.actual_live_mode_enabled is False
    assert result.live_order_executed is False
    assert result.real_adapter_call_performed is False
    assert result.telegram_real_send is False
    assert len(result.lockbox_artifact_sha256) == 64
    assert len(result.lockbox_release_package_sha256) == 64
    assert len(result.lockbox_preflight_result_sha256) == 64

    result_path = tmp_path / "final_gate.json"
    result_path.write_text(json.dumps(result.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
    validation = validate_production_cutover_final_gate_result(result_path)
    assert validation.status == "STEP198_PRODUCTION_CUTOVER_FINAL_GATE_VALIDATION_OK"
    assert validation.result_hash_valid is True
    assert validation.final_gate_ready is True
    assert validation.confirmation_phrase_not_stored_raw is True
    assert validation.cutover_not_executed is True
    assert validation.live_mode_not_enabled is True
    assert validation.blocking_failure_count == 0


def test_step198_final_gate_blocks_tampered_lockbox(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    lockbox = create_production_cutover_lockbox_artifact(
        root,
        operator_id="step198_test_admin",
        operator_role="admin",
        release_zip=tmp_path / "release.zip",
        write_output=False,
    )
    payload = lockbox.to_dict()
    payload["preflight_cutover_allowed"] = False
    lockbox_path = tmp_path / "tampered_lockbox.json"
    lockbox_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    result = evaluate_production_cutover_final_gate(root, lockbox_path=lockbox_path, write_output=False)
    assert result.status == "STEP198_PRODUCTION_CUTOVER_FINAL_GATE_BLOCKED"
    assert result.final_gate_ready is False
    assert "LOCKBOX_VALIDATION_NOT_OK" in result.blocking_reasons
    assert "LOCKBOX_PREFLIGHT_CUTOVER_NOT_ALLOWED" in result.blocking_reasons
    assert result.actual_cutover_executed is False
    assert result.actual_live_mode_enabled is False


def test_step198_final_gate_does_not_store_or_execute_live_state(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    lockbox = create_production_cutover_lockbox_artifact(
        root,
        operator_id="step198_test_admin",
        operator_role="admin",
        release_zip=tmp_path / "release.zip",
        write_output=False,
    )
    lockbox_path = tmp_path / "lockbox.json"
    lockbox_path.write_text(json.dumps(lockbox.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
    result = evaluate_production_cutover_final_gate(root, lockbox_path=lockbox_path, write_output=False)
    raw = json.dumps(result.to_dict(), ensure_ascii=False)

    assert DEFAULT_CUTOVER_CONFIRMATION_PHRASE not in raw
    assert result.final_gate_only is True
    assert result.cutover_execution_allowed is False
    assert result.live_mode_enable_allowed is False
    assert result.actual_cutover_executed is False
    assert result.actual_live_mode_enabled is False
    assert result.live_order_executed is False
    assert result.real_adapter_call_performed is False
    assert result.telegram_real_send is False
    assert result.auto_live_apply is False
    assert result.auto_recovery_execute is False
