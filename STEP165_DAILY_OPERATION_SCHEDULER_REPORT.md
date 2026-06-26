# Step165 — Telegram Dry-Run / Scheduler / Daily Operation Flow

## Summary

Step165 connects the Step164 permission audit and Telegram summary layer into a safe daily operation flow.

Pipeline:

```text
Research / Feature Pipeline
→ ResearchSignal v2
→ Trading Bot Permission Gate
→ Permission Audit Log
→ Paper Risk-Level Report
→ Telegram Message Build
→ Telegram Dry-Run Delivery
→ Scheduler Plan + Scheduler Health
```

## New files

- `notify/telegram_dry_run.py`
- `scheduler/daily_scheduler.py`
- `scheduler/daily_operation_flow.py`
- `run_step165_daily_operation.py`
- `run_step165_scheduler_validation.py`
- `run_step165_daily_operation.bat`
- `tests/test_step165_daily_operation_scheduler.py`

## New outputs

- `storage/latest/daily_operation_result.json`
- `storage/latest/scheduler_plan.json`
- `storage/latest/scheduler_health_result.json`
- `storage/latest/telegram_delivery_latest.json`
- `storage/telegram_daily_report_delivery_result.json`

## Safety defaults

```env
TELEGRAM_DELIVERY_MODE=dry_run
TELEGRAM_DRY_RUN=true
SCHEDULER_ENABLED=false
LIVE_TRADING_ENABLED=false
```

## Validation

```bash
python -m pytest -q
python run_step165_scheduler_validation.py
python run_step165_daily_operation.py
```

## Next step

Step166 should add production readiness checks around the daily flow:

- missing output recovery
- report quality scoring
- stale data warnings
- Telegram send approval checklist
- scheduler failure notification
