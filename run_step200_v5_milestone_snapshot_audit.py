from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.crypto_ai_system.package_audit import (
    create_production_cutover_lockbox_artifact,
    evaluate_production_cutover_final_gate,
    export_production_cutover_operator_checklist,
    build_v5_milestone_snapshot_audit,
    validate_v5_milestone_snapshot_audit,
)


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def main() -> None:
    root = Path(__file__).resolve().parent

    # Refresh the final cutover evidence chain so the milestone snapshot is tied
    # to current package artifacts. This still creates evidence only: no live
    # mode enable, no venue adapter call, no order, and no Telegram send.
    lockbox = create_production_cutover_lockbox_artifact(
        root,
        operator_id="step200_milestone_audit_admin",
        operator_role="admin",
        write_output=True,
    )
    lockbox_path = root / "storage/latest/production_cutover_lockbox_latest.json"
    final_gate = evaluate_production_cutover_final_gate(root, lockbox_path=lockbox_path, write_output=True)
    final_gate_path = root / "storage/latest/production_cutover_final_gate_latest.json"
    checklist = export_production_cutover_operator_checklist(
        root,
        final_gate_path=final_gate_path,
        lockbox_path=lockbox_path,
        release_zip=lockbox.release_package_path,
        write_output=True,
    )

    snapshot = build_v5_milestone_snapshot_audit(root, write_output=True)
    validation = validate_v5_milestone_snapshot_audit(snapshot.json_path)

    ok = (
        lockbox.status == "STEP197_PRODUCTION_CUTOVER_LOCKBOX_CREATED"
        and final_gate.status == "STEP198_PRODUCTION_CUTOVER_FINAL_GATE_READY"
        and checklist.status == "STEP199_PRODUCTION_CUTOVER_OPERATOR_CHECKLIST_EXPORTED"
        and snapshot.status == "STEP200_V5_MILESTONE_SNAPSHOT_AUDIT_OK"
        and validation.status == "STEP200_V5_MILESTONE_SNAPSHOT_AUDIT_VALIDATION_OK"
        and snapshot.review_ready is True
        and snapshot.production_cutover_executable is False
        and snapshot.live_mode_enable_allowed is False
        and snapshot.actual_cutover_executed is False
        and snapshot.actual_live_mode_enabled is False
        and snapshot.live_order_executed is False
        and snapshot.real_adapter_call_performed is False
        and snapshot.telegram_real_send is False
        and validation.no_live_side_effects is True
    )

    payload = {
        "status": "STEP200_V5_MILESTONE_SNAPSHOT_AUDIT_OK" if ok else "STEP200_V5_MILESTONE_SNAPSHOT_AUDIT_FAILED",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "lockbox": lockbox.to_dict(),
        "final_gate": final_gate.to_dict(),
        "checklist": checklist.to_dict(),
        "snapshot": snapshot.to_dict(),
        "validation": validation.to_dict(),
        "milestone_number": snapshot.milestone_number,
        "readiness_status": snapshot.readiness_status,
        "review_ready": snapshot.review_ready,
        "phase_count": snapshot.phase_count,
        "required_step_reports_present": snapshot.required_step_reports_present,
        "required_step_reports_expected": snapshot.required_step_reports_expected,
        "package_total_files": snapshot.package_total_files,
        "package_test_files": snapshot.package_test_files,
        "package_runner_files": snapshot.package_runner_files,
        "release_zip_exists": snapshot.release_zip_exists,
        "release_zip_sha256": snapshot.release_zip_sha256,
        "production_cutover_executable": snapshot.production_cutover_executable,
        "live_mode_enable_allowed": snapshot.live_mode_enable_allowed,
        "actual_cutover_executed": snapshot.actual_cutover_executed,
        "actual_live_mode_enabled": snapshot.actual_live_mode_enabled,
        "live_order_executed": snapshot.live_order_executed,
        "real_adapter_call_performed": snapshot.real_adapter_call_performed,
        "telegram_real_send": snapshot.telegram_real_send,
        "auto_live_apply": snapshot.auto_live_apply,
    }
    write_json(root / "STEP200_V5_BUILD_VALIDATION.json", payload)
    write_json(root / "data/reports/step200_v5_milestone_snapshot_validation.json", payload)

    report = root / "STEP200_V5_MILESTONE_SNAPSHOT_AUDIT_REPORT.md"
    report.write_text(
        "# Step200 v5 Milestone 200 System Snapshot + End-to-End Audit Report\n\n"
        "## Result\n"
        f"- Status: `{payload['status']}`\n"
        f"- Readiness status: `{snapshot.readiness_status}`\n"
        f"- Review ready: {snapshot.review_ready}\n"
        f"- Phase count: {snapshot.phase_count}\n"
        f"- Required reports: {snapshot.required_step_reports_present} / {snapshot.required_step_reports_expected}\n"
        f"- Package total files: {snapshot.package_total_files}\n"
        f"- Package test files: {snapshot.package_test_files}\n"
        f"- Package runner files: {snapshot.package_runner_files}\n"
        f"- Snapshot report: `{snapshot.report_path}`\n"
        "\n## Safety Boundary\n"
        f"- production_cutover_executable: {snapshot.production_cutover_executable}\n"
        f"- live_mode_enable_allowed: {snapshot.live_mode_enable_allowed}\n"
        f"- actual_cutover_executed: {snapshot.actual_cutover_executed}\n"
        f"- actual_live_mode_enabled: {snapshot.actual_live_mode_enabled}\n"
        f"- live_order_executed: {snapshot.live_order_executed}\n"
        f"- real_adapter_call_performed: {snapshot.real_adapter_call_performed}\n"
        f"- telegram_real_send: {snapshot.telegram_real_send}\n",
        encoding="utf-8",
    )

    if payload["status"] != "STEP200_V5_MILESTONE_SNAPSHOT_AUDIT_OK":
        raise SystemExit(json.dumps(payload, indent=2, ensure_ascii=False))

    print("STEP200_V5_MILESTONE_SNAPSHOT_AUDIT_OK")
    print(f"milestone_number: {snapshot.milestone_number}")
    print(f"readiness_status: {snapshot.readiness_status}")
    print(f"review_ready: {snapshot.review_ready}")
    print(f"phase_count: {snapshot.phase_count}")
    print(f"required_step_reports: {snapshot.required_step_reports_present}/{snapshot.required_step_reports_expected}")
    print(f"package_total_files: {snapshot.package_total_files}")
    print(f"package_test_files: {snapshot.package_test_files}")
    print(f"package_runner_files: {snapshot.package_runner_files}")
    print(f"production_cutover_executable: {snapshot.production_cutover_executable}")
    print(f"live_mode_enable_allowed: {snapshot.live_mode_enable_allowed}")
    print(f"actual_cutover_executed: {snapshot.actual_cutover_executed}")
    print(f"actual_live_mode_enabled: {snapshot.actual_live_mode_enabled}")
    print("live_order_executed: False")
    print("telegram_real_send: False")


if __name__ == "__main__":
    main()
