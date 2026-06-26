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
    validate_production_cutover_operator_checklist,
)


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def main() -> None:
    root = Path(__file__).resolve().parent

    # Refresh the Step197/198 evidence chain for a deterministic Step199 export.
    # This still only creates evidence artifacts and a release ZIP; it does not
    # enable live mode, send Telegram, or call venue adapters.
    lockbox = create_production_cutover_lockbox_artifact(
        root,
        operator_id="step199_operator_review_admin",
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
    validation = validate_production_cutover_operator_checklist(checklist.json_path)

    ok = (
        lockbox.status == "STEP197_PRODUCTION_CUTOVER_LOCKBOX_CREATED"
        and final_gate.status == "STEP198_PRODUCTION_CUTOVER_FINAL_GATE_READY"
        and checklist.status == "STEP199_PRODUCTION_CUTOVER_OPERATOR_CHECKLIST_EXPORTED"
        and validation.status == "STEP199_PRODUCTION_CUTOVER_OPERATOR_CHECKLIST_VALIDATION_OK"
        and checklist.checklist_ready_for_operator_review is True
        and checklist.production_cutover_executable is False
        and checklist.live_mode_enable_allowed is False
        and checklist.actual_cutover_executed is False
        and checklist.actual_live_mode_enabled is False
        and checklist.live_order_executed is False
        and checklist.real_adapter_call_performed is False
        and checklist.telegram_real_send is False
        and validation.raw_confirmation_phrase_absent is True
    )

    payload = {
        "status": "STEP199_V5_PRODUCTION_CUTOVER_OPERATOR_CHECKLIST_OK" if ok else "STEP199_V5_PRODUCTION_CUTOVER_OPERATOR_CHECKLIST_FAILED",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "lockbox": lockbox.to_dict(),
        "final_gate": final_gate.to_dict(),
        "checklist": checklist.to_dict(),
        "validation": validation.to_dict(),
        "checklist_id": checklist.checklist_id,
        "checklist_ready_for_operator_review": checklist.checklist_ready_for_operator_review,
        "checklist_markdown_path": checklist.markdown_path,
        "release_package_sha256": checklist.release_package_sha256,
        "lockbox_artifact_sha256": checklist.lockbox_artifact_sha256,
        "final_gate_result_sha256": checklist.final_gate_result_sha256,
        "blocking_failure_count": checklist.blocking_failure_count,
        "production_cutover_executable": checklist.production_cutover_executable,
        "live_mode_enable_allowed": checklist.live_mode_enable_allowed,
        "actual_cutover_executed": checklist.actual_cutover_executed,
        "actual_live_mode_enabled": checklist.actual_live_mode_enabled,
        "live_order_executed": checklist.live_order_executed,
        "real_adapter_call_performed": checklist.real_adapter_call_performed,
        "telegram_real_send": checklist.telegram_real_send,
        "auto_live_apply": checklist.auto_live_apply,
    }
    write_json(root / "STEP199_V5_BUILD_VALIDATION.json", payload)
    write_json(root / "data/reports/step199_production_cutover_operator_checklist_validation.json", payload)

    report = root / "STEP199_V5_PRODUCTION_CUTOVER_OPERATOR_CHECKLIST_REPORT.md"
    report.write_text(
        "# Step199 v5 Production Cutover Operator Checklist Export\n\n"
        "## Result\n"
        f"- Status: `{payload['status']}`\n"
        f"- Checklist ID: `{checklist.checklist_id}`\n"
        f"- Checklist ready for operator review: {checklist.checklist_ready_for_operator_review}\n"
        f"- Checklist item count: {checklist.checklist_item_count}\n"
        f"- Passed item count: {checklist.passed_item_count}\n"
        f"- Blocking failure count: {checklist.blocking_failure_count}\n"
        f"- Markdown checklist: `{checklist.markdown_path}`\n"
        "\n## Evidence hashes\n"
        f"- Release package SHA256: `{checklist.release_package_sha256}`\n"
        f"- Lockbox artifact SHA256: `{checklist.lockbox_artifact_sha256}`\n"
        f"- Final gate result SHA256: `{checklist.final_gate_result_sha256}`\n"
        f"- Preflight result SHA256: `{checklist.preflight_result_sha256}`\n"
        "\n## Safety Boundary\n"
        f"- production_cutover_executable: {checklist.production_cutover_executable}\n"
        f"- live_mode_enable_allowed: {checklist.live_mode_enable_allowed}\n"
        f"- actual_cutover_executed: {checklist.actual_cutover_executed}\n"
        f"- actual_live_mode_enabled: {checklist.actual_live_mode_enabled}\n"
        f"- live_order_executed: {checklist.live_order_executed}\n"
        f"- real_adapter_call_performed: {checklist.real_adapter_call_performed}\n"
        f"- telegram_real_send: {checklist.telegram_real_send}\n",
        encoding="utf-8",
    )

    if payload["status"] != "STEP199_V5_PRODUCTION_CUTOVER_OPERATOR_CHECKLIST_OK":
        raise SystemExit(json.dumps(payload, indent=2, ensure_ascii=False))

    print("STEP199_V5_PRODUCTION_CUTOVER_OPERATOR_CHECKLIST_OK")
    print(f"checklist_id: {checklist.checklist_id}")
    print(f"checklist_ready_for_operator_review: {checklist.checklist_ready_for_operator_review}")
    print(f"checklist_item_count: {checklist.checklist_item_count}")
    print(f"passed_item_count: {checklist.passed_item_count}")
    print(f"blocking_failure_count: {checklist.blocking_failure_count}")
    print(f"markdown_path: {checklist.markdown_path}")
    print(f"production_cutover_executable: {checklist.production_cutover_executable}")
    print(f"live_mode_enable_allowed: {checklist.live_mode_enable_allowed}")
    print(f"actual_cutover_executed: {checklist.actual_cutover_executed}")
    print(f"actual_live_mode_enabled: {checklist.actual_live_mode_enabled}")
    print("live_order_executed: False")
    print("telegram_real_send: False")


if __name__ == "__main__":
    main()
