from __future__ import annotations

import json
from pathlib import Path

from src.crypto_ai_system.package_audit.production_cutover_lockbox import (
    DEFAULT_LOCKBOX_ACKNOWLEDGEMENT_STATEMENT,
    create_production_cutover_lockbox_artifact,
    validate_production_cutover_lockbox_artifact,
)
from src.crypto_ai_system.package_audit.production_cutover_preflight import DEFAULT_CUTOVER_CONFIRMATION_PHRASE


def test_step197_lockbox_created_and_validated_without_cutover(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    artifact_path = tmp_path / "lockbox.json"
    artifact = create_production_cutover_lockbox_artifact(
        root,
        operator_id="test_admin",
        operator_role="admin",
        release_zip=tmp_path / "release.zip",
        write_output=False,
    )
    assert artifact.status == "STEP197_PRODUCTION_CUTOVER_LOCKBOX_CREATED"
    assert artifact.approval_id
    assert len(artifact.release_package_sha256) == 64
    assert len(artifact.preflight_result_sha256) == 64
    assert artifact.preflight_status == "STEP195_PRODUCTION_CUTOVER_PREFLIGHT_READY"
    assert artifact.preflight_cutover_allowed is True
    assert artifact.simulation_ready is True
    assert artifact.lockbox_only is True
    assert artifact.actual_cutover_executed is False
    assert artifact.actual_live_mode_enabled is False
    assert artifact.live_order_executed is False
    assert artifact.real_adapter_call_performed is False
    assert artifact.telegram_real_send is False

    artifact_path.write_text(json.dumps(artifact.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
    validation = validate_production_cutover_lockbox_artifact(artifact_path)
    assert validation.status == "STEP197_PRODUCTION_CUTOVER_LOCKBOX_VALIDATION_OK"
    assert validation.artifact_hash_valid is True
    assert validation.release_package_hash_present is True
    assert validation.preflight_hash_present is True
    assert validation.approval_identity_present is True
    assert validation.confirmation_phrase_not_stored_raw is True
    assert validation.cutover_not_executed is True
    assert validation.live_mode_not_enabled is True
    assert validation.blocking_failure_count == 0


def test_step197_lockbox_blocks_wrong_acknowledgement_or_confirmation(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    bad_ack = create_production_cutover_lockbox_artifact(
        root,
        operator_id="test_admin",
        acknowledgement_statement="I_DO_NOT_ACKNOWLEDGE",
        release_zip=tmp_path / "bad_ack_release.zip",
        write_output=False,
    )
    assert bad_ack.status == "STEP197_PRODUCTION_CUTOVER_LOCKBOX_BLOCKED"
    assert "ACKNOWLEDGEMENT_STATEMENT_MISMATCH" in bad_ack.blocking_reasons
    assert bad_ack.actual_cutover_executed is False

    bad_phrase = create_production_cutover_lockbox_artifact(
        root,
        operator_id="test_admin",
        acknowledgement_statement=DEFAULT_LOCKBOX_ACKNOWLEDGEMENT_STATEMENT,
        confirmation_phrase="WRONG_PHRASE",
        release_zip=tmp_path / "bad_phrase_release.zip",
        write_output=False,
    )
    assert bad_phrase.status == "STEP197_PRODUCTION_CUTOVER_LOCKBOX_BLOCKED"
    assert "CONFIRMATION_PHRASE_MISMATCH" in bad_phrase.blocking_reasons
    assert "PREFLIGHT_NOT_READY" in bad_phrase.blocking_reasons
    assert bad_phrase.actual_live_mode_enabled is False


def test_step197_lockbox_does_not_store_raw_confirmation_phrase(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    artifact = create_production_cutover_lockbox_artifact(
        root,
        operator_id="test_admin",
        confirmation_phrase=DEFAULT_CUTOVER_CONFIRMATION_PHRASE,
        release_zip=tmp_path / "release.zip",
        write_output=False,
    )
    raw = json.dumps(artifact.to_dict(), ensure_ascii=False)
    assert DEFAULT_CUTOVER_CONFIRMATION_PHRASE not in raw
    assert len(artifact.confirmation_phrase_sha256) == 64
    assert artifact.confirmation_phrase_matched is True
