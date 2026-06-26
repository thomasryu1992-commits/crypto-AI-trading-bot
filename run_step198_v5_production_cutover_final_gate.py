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
    render_production_cutover_final_gate_report,
    validate_production_cutover_final_gate_result,
)


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def main() -> None:
    root = Path(__file__).resolve().parent

    # Step198 creates a fresh validation lockbox if one is not already present.
    # This still only creates evidence and release artifacts; it does not enable live mode.
    lockbox = create_production_cutover_lockbox_artifact(
        root,
        operator_id="step198_final_gate_operator",
        operator_role="admin",
        write_output=True,
    )
    lockbox_path = root / "storage/latest/production_cutover_lockbox_latest.json"
    result = evaluate_production_cutover_final_gate(root, lockbox_path=lockbox_path, write_output=True)
    result_path = root / "storage/latest/production_cutover_final_gate_latest.json"
    validation = validate_production_cutover_final_gate_result(result_path)

    ok = (
        lockbox.status == "STEP197_PRODUCTION_CUTOVER_LOCKBOX_CREATED"
        and result.status == "STEP198_PRODUCTION_CUTOVER_FINAL_GATE_READY"
        and validation.status == "STEP198_PRODUCTION_CUTOVER_FINAL_GATE_VALIDATION_OK"
        and result.final_gate_ready is True
        and result.cutover_execution_allowed is False
        and result.live_mode_enable_allowed is False
        and result.actual_cutover_executed is False
        and result.actual_live_mode_enabled is False
        and result.live_order_executed is False
        and result.real_adapter_call_performed is False
        and result.telegram_real_send is False
        and result.auto_live_apply is False
    )

    payload = {
        "status": "STEP198_V5_PRODUCTION_CUTOVER_FINAL_GATE_OK" if ok else "STEP198_V5_PRODUCTION_CUTOVER_FINAL_GATE_FAILED",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "lockbox": lockbox.to_dict(),
        "final_gate": result.to_dict(),
        "validation": validation.to_dict(),
        "gate_id": result.gate_id,
        "lockbox_approval_id": result.lockbox_approval_id,
        "final_gate_ready": result.final_gate_ready,
        "cutover_execution_allowed": result.cutover_execution_allowed,
        "live_mode_enable_allowed": result.live_mode_enable_allowed,
        "actual_cutover_executed": result.actual_cutover_executed,
        "actual_live_mode_enabled": result.actual_live_mode_enabled,
        "live_order_executed": result.live_order_executed,
        "real_adapter_call_performed": result.real_adapter_call_performed,
        "telegram_real_send": result.telegram_real_send,
        "auto_live_apply": result.auto_live_apply,
        "auto_recovery_execute": result.auto_recovery_execute,
        "blocking_failure_count": validation.blocking_failure_count,
    }
    write_json(root / "STEP198_V5_BUILD_VALIDATION.json", payload)
    write_json(root / "data/reports/step198_production_cutover_final_gate_validation.json", payload)
    (root / "STEP198_V5_PRODUCTION_CUTOVER_FINAL_GATE_REPORT.md").write_text(
        render_production_cutover_final_gate_report(result, validation), encoding="utf-8"
    )

    if payload["status"] != "STEP198_V5_PRODUCTION_CUTOVER_FINAL_GATE_OK":
        raise SystemExit(json.dumps(payload, indent=2, ensure_ascii=False))

    print("STEP198_V5_PRODUCTION_CUTOVER_FINAL_GATE_OK")
    print(f"gate_id: {result.gate_id}")
    print(f"lockbox_approval_id: {result.lockbox_approval_id}")
    print(f"final_gate_ready: {result.final_gate_ready}")
    print(f"cutover_execution_allowed: {result.cutover_execution_allowed}")
    print(f"live_mode_enable_allowed: {result.live_mode_enable_allowed}")
    print(f"actual_cutover_executed: {result.actual_cutover_executed}")
    print(f"actual_live_mode_enabled: {result.actual_live_mode_enabled}")
    print("live_order_executed: False")
    print("telegram_real_send: False")


if __name__ == "__main__":
    main()
