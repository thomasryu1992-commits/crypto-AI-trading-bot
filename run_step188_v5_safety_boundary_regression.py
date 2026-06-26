from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from crypto_ai_system.safety.safety_boundary_regression import run_safety_boundary_regression


def main() -> int:
    result = run_safety_boundary_regression(root=Path('.'), write_output=True)
    build = {
        "step": "Step188",
        "name": "v5 Safety Boundary Regression Suite",
        "validation_status": result.get("status"),
        "passed": result.get("passed"),
        "check_count": result.get("check_count"),
        "failed_count": result.get("failed_count"),
        "live_order_executed": result.get("live_order_executed"),
        "real_adapter_call_performed": result.get("real_adapter_call_performed"),
        "telegram_real_send": result.get("telegram_real_send"),
        "live_mutation_performed": result.get("live_mutation_performed"),
        "auto_live_apply": result.get("auto_live_apply"),
        "auto_recovery_execute": result.get("auto_recovery_execute"),
    }
    Path("STEP188_V5_BUILD_VALIDATION.json").write_text(json.dumps(build, indent=2, sort_keys=True), encoding="utf-8")
    print(result.get("status"))
    print(f"passed_checks: {result.get('passed_count')}/{result.get('check_count')}")
    print(f"live_order_executed: {result.get('live_order_executed')}")
    print(f"telegram_real_send: {result.get('telegram_real_send')}")
    return 0 if result.get("passed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
