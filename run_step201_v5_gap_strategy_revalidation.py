from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from crypto_ai_system.package_audit.roadmap_gap_report import (  # noqa: E402
    STEP201_ROADMAP_STATUS_OK,
    STEP201_ROADMAP_VALIDATION_OK,
    build_v5_roadmap_gap_report,
    validate_v5_roadmap_gap_report,
)
from crypto_ai_system.backtest.strategy_validation_plan import (  # noqa: E402
    STEP201_STRATEGY_PLAN_STATUS_OK,
    STEP201_STRATEGY_PLAN_VALIDATION_OK,
    build_strategy_backtest_revalidation_plan,
    validate_strategy_backtest_revalidation_plan,
)


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True), encoding="utf-8")


def main() -> None:
    gap_report = build_v5_roadmap_gap_report(ROOT, write_output=True)
    gap_validation = validate_v5_roadmap_gap_report(gap_report.json_path)

    strategy_plan = build_strategy_backtest_revalidation_plan(ROOT, write_output=True)
    strategy_validation = validate_strategy_backtest_revalidation_plan(strategy_plan.json_path)

    ok = (
        gap_report.status == STEP201_ROADMAP_STATUS_OK
        and gap_validation.status == STEP201_ROADMAP_VALIDATION_OK
        and strategy_plan.status == STEP201_STRATEGY_PLAN_STATUS_OK
        and strategy_validation.status == STEP201_STRATEGY_PLAN_VALIDATION_OK
        and gap_report.production_cutover_executable is False
        and gap_report.live_mode_enable_allowed is False
        and strategy_plan.backtest_execution_performed is False
        and strategy_plan.live_order_executed is False
        and strategy_plan.real_adapter_call_performed is False
        and strategy_plan.telegram_real_send is False
    )

    payload = {
        "status": "STEP201_V5_GAP_STRATEGY_REVALIDATION_OK" if ok else "STEP201_V5_GAP_STRATEGY_REVALIDATION_FAILED",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "gap_report": gap_report.to_dict(),
        "gap_validation": gap_validation.to_dict(),
        "strategy_plan": strategy_plan.to_dict(),
        "strategy_validation": strategy_validation.to_dict(),
        "priority_1_items": gap_report.priority_1_items,
        "priority_3_items": gap_report.priority_3_items,
        "live_cutover_blockers": gap_report.live_cutover_blockers,
        "strategy_validation_blockers": gap_report.strategy_validation_blockers,
        "strategy_experiment_count": strategy_plan.experiment_count,
        "strategy_comparison_groups": len(strategy_plan.comparison_groups),
        "backtest_execution_performed": strategy_plan.backtest_execution_performed,
        "production_cutover_executable": gap_report.production_cutover_executable,
        "live_mode_enable_allowed": gap_report.live_mode_enable_allowed,
        "live_order_executed": False,
        "real_adapter_call_performed": False,
        "telegram_real_send": False,
    }
    write_json(ROOT / "STEP201_V5_BUILD_VALIDATION.json", payload)
    write_json(ROOT / "data/reports/step201_v5_gap_strategy_revalidation_result.json", payload)

    report = ROOT / "STEP201_V5_GAP_STRATEGY_REVALIDATION_REPORT.md"
    report.write_text(
        "# Step201 v5 Roadmap Gap + Strategy Backtest Revalidation Report\n\n"
        "## Result\n"
        f"- Status: `{payload['status']}`\n"
        f"- Priority 1 items: {gap_report.priority_1_items}\n"
        f"- Priority 3 items: {gap_report.priority_3_items}\n"
        f"- Live-cutover blockers: {gap_report.live_cutover_blockers}\n"
        f"- Strategy-validation blockers: {gap_report.strategy_validation_blockers}\n"
        f"- Strategy experiment count: {strategy_plan.experiment_count}\n"
        f"- Strategy comparison groups: {len(strategy_plan.comparison_groups)}\n"
        f"- Gap report: `{gap_report.markdown_path}`\n"
        f"- Strategy plan: `{strategy_plan.markdown_path}`\n"
        "\n## Safety Boundary\n"
        f"- production_cutover_executable: {gap_report.production_cutover_executable}\n"
        f"- live_mode_enable_allowed: {gap_report.live_mode_enable_allowed}\n"
        f"- backtest_execution_performed: {strategy_plan.backtest_execution_performed}\n"
        f"- live_order_executed: {strategy_plan.live_order_executed}\n"
        f"- real_adapter_call_performed: {strategy_plan.real_adapter_call_performed}\n"
        f"- telegram_real_send: {strategy_plan.telegram_real_send}\n",
        encoding="utf-8",
    )

    if not ok:
        raise SystemExit(json.dumps(payload, indent=2, ensure_ascii=False))

    print("STEP201_V5_GAP_STRATEGY_REVALIDATION_OK")
    print(f"priority_1_items: {gap_report.priority_1_items}")
    print(f"priority_3_items: {gap_report.priority_3_items}")
    print(f"live_cutover_blockers: {gap_report.live_cutover_blockers}")
    print(f"strategy_validation_blockers: {gap_report.strategy_validation_blockers}")
    print(f"strategy_experiment_count: {strategy_plan.experiment_count}")
    print(f"strategy_comparison_groups: {len(strategy_plan.comparison_groups)}")
    print(f"available_price_timeframes: {strategy_plan.available_price_timeframes}")
    print(f"backtest_execution_performed: {strategy_plan.backtest_execution_performed}")
    print("live_order_executed: False")
    print("telegram_real_send: False")


if __name__ == "__main__":
    main()
