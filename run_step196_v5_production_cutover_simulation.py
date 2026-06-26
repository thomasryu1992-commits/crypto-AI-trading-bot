from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.crypto_ai_system.package_audit import (
    render_production_cutover_simulation_report,
    run_production_cutover_simulation,
    write_production_cutover_simulation_result,
)


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def main() -> None:
    root = Path(__file__).resolve().parent
    result = run_production_cutover_simulation(
        root,
        fixture_parent=None,
        cleanup_fixture=True,
        run_release_smoke=False,
        run_safety_regression=False,
    )
    payload = {
        "status": "STEP196_V5_PRODUCTION_CUTOVER_SIMULATION_OK" if result.status == "STEP196_PRODUCTION_CUTOVER_SIMULATION_READY" else "STEP196_V5_PRODUCTION_CUTOVER_SIMULATION_BLOCKED",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "simulation": result.to_dict(),
        "preflight_status": result.preflight_status,
        "preflight_cutover_allowed": result.preflight_cutover_allowed,
        "actual_cutover_executed": result.actual_cutover_executed,
        "actual_live_mode_enabled": result.actual_live_mode_enabled,
        "placeholder_credentials_used": result.placeholder_credentials_used,
        "real_secrets_present": result.real_secrets_present,
        "destructive_action_performed": result.destructive_action_performed,
        "functional_code_removed": result.functional_code_removed,
        "live_order_executed": result.live_order_executed,
        "real_adapter_call_performed": result.real_adapter_call_performed,
        "telegram_real_send": result.telegram_real_send,
        "auto_live_apply": result.auto_live_apply,
        "auto_recovery_execute": result.auto_recovery_execute,
    }
    write_production_cutover_simulation_result(result, root / "storage/latest/step196_production_cutover_simulation_result.json")
    write_json(root / "data/reports/step196_production_cutover_simulation_result.json", payload)
    write_json(root / "STEP196_V5_BUILD_VALIDATION.json", payload)
    (root / "STEP196_V5_PRODUCTION_CUTOVER_SIMULATION_REPORT.md").write_text(
        render_production_cutover_simulation_report(result), encoding="utf-8"
    )

    if result.status != "STEP196_PRODUCTION_CUTOVER_SIMULATION_READY":
        raise SystemExit(json.dumps(payload, indent=2, ensure_ascii=False))
    print("STEP196_V5_PRODUCTION_CUTOVER_SIMULATION_OK")
    print(f"preflight_status: {result.preflight_status}")
    print(f"preflight_cutover_allowed: {result.preflight_cutover_allowed}")
    print(f"actual_cutover_executed: {result.actual_cutover_executed}")
    print(f"actual_live_mode_enabled: {result.actual_live_mode_enabled}")
    print(f"placeholder_credentials_used: {result.placeholder_credentials_used}")
    print(f"real_secrets_present: {result.real_secrets_present}")
    print("live_order_executed: False")
    print("telegram_real_send: False")


if __name__ == "__main__":
    main()
