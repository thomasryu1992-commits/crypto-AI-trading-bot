from __future__ import annotations

import json
from pathlib import Path

from src.crypto_ai_system.package_audit.production_cutover_final_gate import evaluate_production_cutover_final_gate
from src.crypto_ai_system.package_audit.production_cutover_lockbox import create_production_cutover_lockbox_artifact
from src.crypto_ai_system.package_audit.production_cutover_operator_checklist import export_production_cutover_operator_checklist
from src.crypto_ai_system.package_audit.v5_milestone_snapshot_audit import (
    build_v5_milestone_snapshot_audit,
    render_v5_milestone_snapshot_audit_markdown,
    validate_v5_milestone_snapshot_audit,
)


def _prepare_step200_chain(root: Path, tmp_path: Path) -> None:
    release_zip = tmp_path / "step200_release.zip"
    lockbox = create_production_cutover_lockbox_artifact(
        root,
        operator_id="step200_test_admin",
        operator_role="admin",
        release_zip=release_zip,
        write_output=False,
    )
    lockbox_path = root / "storage/latest/production_cutover_lockbox_latest.json"
    lockbox_path.parent.mkdir(parents=True, exist_ok=True)
    lockbox_path.write_text(json.dumps(lockbox.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")

    final_gate = evaluate_production_cutover_final_gate(root, lockbox_path=lockbox_path, write_output=False)
    final_gate_path = root / "storage/latest/production_cutover_final_gate_latest.json"
    final_gate_path.write_text(json.dumps(final_gate.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")

    checklist = export_production_cutover_operator_checklist(
        root,
        final_gate_path=final_gate_path,
        lockbox_path=lockbox_path,
        release_zip=release_zip,
        write_output=True,
    )
    assert checklist.production_cutover_executable is False
    assert checklist.live_mode_enable_allowed is False


def test_step200_builds_milestone_snapshot_and_audit_report(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    _prepare_step200_chain(root, tmp_path)

    result = build_v5_milestone_snapshot_audit(root, write_output=True)
    assert result.status == "STEP200_V5_MILESTONE_SNAPSHOT_AUDIT_OK"
    assert result.milestone_number == 200
    assert result.review_ready is True
    assert result.readiness_status == "MILESTONE_200_REVIEW_READY_NO_LIVE_EXECUTION"
    assert result.phase_count >= 9
    assert result.required_step_reports_present == result.required_step_reports_expected
    assert result.package_total_files > 0
    assert result.package_test_files >= 40
    assert result.package_runner_files >= 70
    assert result.runtime_config_status == "STEP193_RUNTIME_CONFIG_VALIDATION_OK"
    assert result.secrets_policy_status == "STEP194_SECRETS_POLICY_VALIDATION_OK"
    assert result.operator_checklist_validation_status == "STEP199_PRODUCTION_CUTOVER_OPERATOR_CHECKLIST_VALIDATION_OK"
    assert result.production_cutover_executable is False
    assert result.live_mode_enable_allowed is False
    assert result.actual_cutover_executed is False
    assert result.actual_live_mode_enabled is False
    assert result.live_order_executed is False
    assert result.real_adapter_call_performed is False
    assert result.telegram_real_send is False
    assert result.auto_live_apply is False
    assert result.auto_recovery_execute is False
    assert len(result.result_sha256) == 64

    validation = validate_v5_milestone_snapshot_audit(result.json_path)
    assert validation.status == "STEP200_V5_MILESTONE_SNAPSHOT_AUDIT_VALIDATION_OK"
    assert validation.result_hash_valid is True
    assert validation.report_exists is True
    assert validation.review_ready is True
    assert validation.production_cutover_not_executable is True
    assert validation.live_mode_not_allowed is True
    assert validation.no_live_side_effects is True
    assert validation.required_reports_complete is True
    assert validation.runtime_and_secrets_safe is True
    assert validation.blocking_failure_count == 0


def test_step200_markdown_is_audit_readable_and_non_executing(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    _prepare_step200_chain(root, tmp_path)

    result = build_v5_milestone_snapshot_audit(root, write_output=False)
    markdown = render_v5_milestone_snapshot_audit_markdown(result)
    assert "# Step200 v5 Milestone 200 System Snapshot" in markdown
    assert "## Safety boundary" in markdown
    assert "production_cutover_executable: False" in markdown
    assert "live_mode_enable_allowed: False" in markdown
    assert "actual_cutover_executed: False" in markdown
    assert "telegram_real_send: False" in markdown
    assert "v5_hot_cold_path" in markdown
    assert "production_cutover_evidence" in markdown


def test_step200_validation_fails_on_mutated_live_flag(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    _prepare_step200_chain(root, tmp_path)

    result = build_v5_milestone_snapshot_audit(root, write_output=True)
    path = Path(result.json_path)
    data = json.loads(path.read_text(encoding="utf-8"))
    data["live_order_executed"] = True
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

    validation = validate_v5_milestone_snapshot_audit(path)
    assert validation.status == "STEP200_V5_MILESTONE_SNAPSHOT_AUDIT_VALIDATION_FAILED"
    assert validation.no_live_side_effects is False
    assert "no_live_side_effects" in validation.blocking_failures
