from __future__ import annotations

import json
from pathlib import Path

from src.crypto_ai_system.package_audit.production_cutover_final_gate import evaluate_production_cutover_final_gate
from src.crypto_ai_system.package_audit.production_cutover_lockbox import (
    DEFAULT_CUTOVER_CONFIRMATION_PHRASE,
    create_production_cutover_lockbox_artifact,
)
from src.crypto_ai_system.package_audit.production_cutover_operator_checklist import (
    export_production_cutover_operator_checklist,
    validate_production_cutover_operator_checklist,
)


def _prepare_chain(root: Path, tmp_path: Path) -> tuple[Path, Path, Path]:
    release_zip = tmp_path / "step199_release.zip"
    lockbox = create_production_cutover_lockbox_artifact(
        root,
        operator_id="step199_test_admin",
        operator_role="admin",
        release_zip=release_zip,
        write_output=False,
    )
    lockbox_path = tmp_path / "lockbox.json"
    lockbox_path.write_text(json.dumps(lockbox.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")

    final_gate = evaluate_production_cutover_final_gate(root, lockbox_path=lockbox_path, write_output=False)
    final_gate_path = tmp_path / "final_gate.json"
    final_gate_path.write_text(json.dumps(final_gate.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
    return lockbox_path, final_gate_path, release_zip


def test_step199_exports_operator_review_checklist(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    lockbox_path, final_gate_path, release_zip = _prepare_chain(root, tmp_path)

    result = export_production_cutover_operator_checklist(
        root,
        final_gate_path=final_gate_path,
        lockbox_path=lockbox_path,
        release_zip=release_zip,
        write_output=True,
    )

    assert result.status == "STEP199_PRODUCTION_CUTOVER_OPERATOR_CHECKLIST_EXPORTED"
    assert result.checklist_ready_for_operator_review is True
    assert result.checklist_item_count >= 10
    assert result.blocking_failure_count == 0
    assert len(result.release_package_sha256) == 64
    assert len(result.lockbox_artifact_sha256) == 64
    assert len(result.final_gate_result_sha256) == 64
    assert len(result.preflight_result_sha256) == 64
    assert result.production_cutover_executable is False
    assert result.live_mode_enable_allowed is False
    assert result.actual_cutover_executed is False
    assert result.actual_live_mode_enabled is False
    assert result.live_order_executed is False
    assert result.real_adapter_call_performed is False
    assert result.telegram_real_send is False

    validation = validate_production_cutover_operator_checklist(result.json_path)
    assert validation.status == "STEP199_PRODUCTION_CUTOVER_OPERATOR_CHECKLIST_VALIDATION_OK"
    assert validation.result_hash_valid is True
    assert validation.markdown_exists is True
    assert validation.raw_confirmation_phrase_absent is True
    assert validation.production_cutover_not_executable is True
    assert validation.live_mode_not_allowed is True
    assert validation.blocking_failure_count == 0


def test_step199_checklist_markdown_is_human_readable_and_redacted(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    lockbox_path, final_gate_path, release_zip = _prepare_chain(root, tmp_path)
    result = export_production_cutover_operator_checklist(
        root,
        final_gate_path=final_gate_path,
        lockbox_path=lockbox_path,
        release_zip=release_zip,
        write_output=True,
    )
    markdown = Path(result.markdown_path).read_text(encoding="utf-8")

    assert "Required operator checklist" in markdown
    assert "Release package SHA256" in markdown
    assert "production_cutover_executable: False" in markdown
    assert "live_order_executed: False" in markdown
    assert DEFAULT_CUTOVER_CONFIRMATION_PHRASE not in markdown


def test_step199_validation_blocks_tampered_executable_checklist(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    lockbox_path, final_gate_path, release_zip = _prepare_chain(root, tmp_path)
    result = export_production_cutover_operator_checklist(
        root,
        final_gate_path=final_gate_path,
        lockbox_path=lockbox_path,
        release_zip=release_zip,
        write_output=True,
    )
    payload = result.to_dict()
    payload["production_cutover_executable"] = True
    tampered = tmp_path / "tampered_checklist.json"
    tampered.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    validation = validate_production_cutover_operator_checklist(tampered)
    assert validation.status == "STEP199_PRODUCTION_CUTOVER_OPERATOR_CHECKLIST_VALIDATION_FAILED"
    assert "CHECKLIST_RESULT_HASH_MISMATCH" in validation.blocking_failures
    assert "CUTOVER_EXECUTABLE_OR_EXECUTED" in validation.blocking_failures
    assert validation.live_order_executed is False
    assert validation.telegram_real_send is False
