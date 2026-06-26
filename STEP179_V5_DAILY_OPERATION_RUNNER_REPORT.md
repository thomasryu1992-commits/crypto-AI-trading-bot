# STEP179 V5 Daily Operation Runner

## Purpose
Step179 connects the v5 modules into one full daily shadow-operation flow:

Research/entry candidate sample → HotPathOrderService → Parallel Gate Runner → Production Entry Gate → Shadow Execution → EventBus → StoreWriterWorker → Live Learning Stores → Strategy Feedback → Promotion Gate v2 → v5 Production Readiness → v5 Cutover Checklist → Telegram feedback dry-run.

## Safety Boundary
- Live order execution remains disabled.
- Hot Path does not directly write stores, Telegram, spreadsheets, dashboards, or feedback reports.
- StoreWriterWorker performs Cold Path persistence.
- Feedback candidates are not automatically applied to live.

## Runner
```bash
python run_step179_v5_daily_operation.py
```

Expected status:

```text
STEP179_V5_DAILY_OPERATION_OK
```
