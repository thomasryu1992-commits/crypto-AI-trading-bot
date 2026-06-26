# STEP176 v5 — Live Learning Stores

## Goal
Add the v5 Live Learning Store layer while preserving the Step171 paper-only safety boundary and the Step172/173 Hot Path / Cold Path architecture.

## What changed
Step176 adds append-only Cold Path stores for all signal and decision evidence needed by the future Strategy Feedback Engine and Promotion Gate v2.

New store modules:

- `src/crypto_ai_system/stores/market_snapshot_store.py`
- `src/crypto_ai_system/stores/signal_store.py`
- `src/crypto_ai_system/stores/decision_store.py`
- `src/crypto_ai_system/stores/execution_store.py`
- `src/crypto_ai_system/stores/outcome_store.py`
- `src/crypto_ai_system/stores/missed_trade_store.py`
- `src/crypto_ai_system/stores/base_jsonl_store.py`

Updated worker:

- `src/crypto_ai_system/workers/store_writer_worker.py`

New validation:

- `run_step176_v5_live_learning_stores_validation.py`
- `tests/test_step176_v5_live_learning_stores.py`

## Architecture

```text
HotPathOrderService
→ EventBus
→ StoreWriterWorker
→ Market Snapshot Store
→ Signal Store
→ Decision Store
→ Execution Store
→ Outcome Store
→ Missed Trade Store
```

## Important safety rule
Hot Path still does not write directly to stores, Telegram, spreadsheets, dashboards, or feedback engines. It only publishes EventEnvelope records to EventBus. StoreWriterWorker is responsible for Cold Path persistence.

## Decision types supported

- `EXECUTED`
- `BLOCKED_BY_DATA`
- `BLOCKED_BY_RESEARCH_SIGNAL`
- `BLOCKED_BY_LIQUIDITY`
- `BLOCKED_BY_VENUE_DISAGREEMENT`
- `BLOCKED_BY_RISK`
- `REDUCED_SIZE`
- `SKIPPED_DUPLICATE_SIGNAL`
- `SKIPPED_OPEN_POSITION`
- `EXECUTION_FAILED`

Additional internal compatibility decision types are also supported for current v5 gates:

- `BLOCKED_BY_PARALLEL_GATE`
- `BLOCKED_BY_PRODUCTION_ENTRY_GATE`

## Validation result

```text
python -m pytest -q
→ 108 passed

python run_step176_v5_live_learning_stores_validation.py
→ STEP176_LIVE_LEARNING_STORES_VALIDATION_OK
→ hot_path_status: HOT_PATH_COMPLETED
→ worker_written_events: 5
→ live_order_executed: False
```

## Next step
Step177 should implement Strategy Feedback Engine + Promotion Gate v2 using these stores as the evidence layer.
