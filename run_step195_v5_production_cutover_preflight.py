from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.crypto_ai_system.package_audit import (
    render_production_cutover_preflight_report,
    run_production_cutover_preflight,
    write_production_cutover_preflight_result,
)


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def main() -> None:
    root = Path(__file__).resolve().parent
    result = run_production_cutover_preflight(root, mode="dry_run")
    payload = {
        "status": "STEP195_V5_PRODUCTION_CUTOVER_PREFLIGHT_OK" if result.status == "STEP195_PRODUCTION_CUTOVER_PREFLIGHT_DRY_RUN_OK" else "STEP195_V5_PRODUCTION_CUTOVER_PREFLIGHT_BLOCKED",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "preflight": result.to_dict(),
        "cutover_allowed": result.cutover_allowed,
        "destructive_action_performed": result.destructive_action_performed,
        "functional_code_removed": result.functional_code_removed,
        "live_order_executed": result.live_order_executed,
        "real_adapter_call_performed": result.real_adapter_call_performed,
        "telegram_real_send": result.telegram_real_send,
        "auto_live_apply": result.auto_live_apply,
        "auto_recovery_execute": result.auto_recovery_execute,
    }
    write_production_cutover_preflight_result(result, root / "storage/latest/step195_production_cutover_preflight_result.json")
    write_json(root / "data/reports/step195_production_cutover_preflight_result.json", payload)
    write_json(root / "STEP195_V5_BUILD_VALIDATION.json", payload)
    (root / "STEP195_V5_PRODUCTION_CUTOVER_PREFLIGHT_REPORT.md").write_text(render_production_cutover_preflight_report(result), encoding="utf-8")

    if result.status != "STEP195_PRODUCTION_CUTOVER_PREFLIGHT_DRY_RUN_OK":
        raise SystemExit(json.dumps(payload, indent=2, ensure_ascii=False))
    print("STEP195_V5_PRODUCTION_CUTOVER_PREFLIGHT_OK")
    print(f"preflight_status: {result.status}")
    print(f"cutover_allowed: {result.cutover_allowed}")
    print(f"passed_checks: {result.passed_count}/{result.check_count}")
    print(f"blocking_failure_count: {result.blocking_failure_count}")
    print(f"release_smoke_status: {result.release_smoke_status}")
    print(f"runtime_config_status: {result.runtime_config_status}")
    print(f"secrets_policy_status: {result.secrets_policy_status}")
    print(f"safety_regression_status: {result.safety_regression_status}")
    print("live_order_executed: False")
    print("telegram_real_send: False")


if __name__ == "__main__":
    main()
