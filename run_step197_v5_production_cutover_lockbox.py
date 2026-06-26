from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.crypto_ai_system.package_audit import (
    create_production_cutover_lockbox_artifact,
    render_production_cutover_lockbox_report,
    validate_production_cutover_lockbox_artifact,
)


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def main() -> None:
    root = Path(__file__).resolve().parent
    artifact = create_production_cutover_lockbox_artifact(
        root,
        operator_id="step197_validation_operator",
        operator_role="admin",
        write_output=True,
    )
    artifact_path = root / "storage/latest/production_cutover_lockbox_latest.json"
    validation = validate_production_cutover_lockbox_artifact(artifact_path)

    payload = {
        "status": "STEP197_V5_PRODUCTION_CUTOVER_LOCKBOX_OK" if artifact.status == "STEP197_PRODUCTION_CUTOVER_LOCKBOX_CREATED" and validation.status == "STEP197_PRODUCTION_CUTOVER_LOCKBOX_VALIDATION_OK" else "STEP197_V5_PRODUCTION_CUTOVER_LOCKBOX_FAILED",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "artifact": artifact.to_dict(),
        "validation": validation.to_dict(),
        "approval_id": artifact.approval_id,
        "operator_id": artifact.operator_id,
        "approval_scope": artifact.approval_scope,
        "release_package_sha256": artifact.release_package_sha256,
        "preflight_result_sha256": artifact.preflight_result_sha256,
        "artifact_sha256": artifact.artifact_sha256,
        "preflight_status": artifact.preflight_status,
        "preflight_cutover_allowed": artifact.preflight_cutover_allowed,
        "actual_cutover_executed": artifact.actual_cutover_executed,
        "actual_live_mode_enabled": artifact.actual_live_mode_enabled,
        "live_order_executed": artifact.live_order_executed,
        "real_adapter_call_performed": artifact.real_adapter_call_performed,
        "telegram_real_send": artifact.telegram_real_send,
        "auto_live_apply": artifact.auto_live_apply,
        "auto_recovery_execute": artifact.auto_recovery_execute,
        "blocking_failure_count": validation.blocking_failure_count,
    }
    write_json(root / "data/reports/step197_production_cutover_lockbox_result.json", payload)
    write_json(root / "STEP197_V5_BUILD_VALIDATION.json", payload)
    (root / "STEP197_V5_PRODUCTION_CUTOVER_LOCKBOX_REPORT.md").write_text(
        render_production_cutover_lockbox_report(artifact, validation), encoding="utf-8"
    )

    if payload["status"] != "STEP197_V5_PRODUCTION_CUTOVER_LOCKBOX_OK":
        raise SystemExit(json.dumps(payload, indent=2, ensure_ascii=False))
    print("STEP197_V5_PRODUCTION_CUTOVER_LOCKBOX_OK")
    print(f"approval_id: {artifact.approval_id}")
    print(f"operator_id: {artifact.operator_id}")
    print(f"preflight_status: {artifact.preflight_status}")
    print(f"preflight_cutover_allowed: {artifact.preflight_cutover_allowed}")
    print(f"artifact_hash_valid: {validation.artifact_hash_valid}")
    print(f"confirmation_phrase_not_stored_raw: {validation.confirmation_phrase_not_stored_raw}")
    print(f"actual_cutover_executed: {artifact.actual_cutover_executed}")
    print(f"actual_live_mode_enabled: {artifact.actual_live_mode_enabled}")
    print("live_order_executed: False")
    print("telegram_real_send: False")


if __name__ == "__main__":
    main()
