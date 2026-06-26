# STEP172 v5 — Hot Path / Cold Path Foundation Report

## Purpose

This step modifies the Step171 paper multi-venue adapter package according to the v5 Hot/Cold Path feedback-loop direction.

The Step171 adapter layer is preserved. This step adds a new Hot Path service, EventBus, Local JSONL queue, Dead Letter Queue, and Cold Path Store Writer Worker.

## Design Decision

Step171 paper-only safety boundary remains unchanged:

- Extended / Hyperliquid / StandX paper adapters are preserved.
- ProductionEntryGate remains as a compatibility layer.
- No live adapter implementation was added.
- No live order can be executed.

New v5 behavior:

```text
Entry Candidate
→ HotPathOrderService
→ ProductionEntryGate compatibility layer
→ VenueRouter paper route
→ Async EventBus publish
→ StoreWriterWorker cold-path consume
```

## Added Modules

```text
src/crypto_ai_system/runtime/hot_path_order_service.py
src/crypto_ai_system/runtime/hot_path_result.py
src/crypto_ai_system/events/event_envelope.py
src/crypto_ai_system/events/event_bus.py
src/crypto_ai_system/events/local_jsonl_event_bus.py
src/crypto_ai_system/events/redis_streams_event_bus.py
src/crypto_ai_system/events/dead_letter_queue.py
src/crypto_ai_system/workers/store_writer_worker.py
```

Compatibility wrappers were also added at:

```text
runtime/
events/
workers/
```

## Hot Path Rules

Hot Path can:

- evaluate gates;
- create OrderIntent;
- route to paper adapter;
- publish events to EventBus.

Hot Path cannot:

- write stores directly;
- update Telegram;
- update spreadsheets;
- run feedback engine;
- refresh StandX JWT;
- send live orders.

## Cold Path Rules

Cold Path worker consumes events and writes:

```text
data/stores/signal_store.jsonl
data/stores/decision_store.jsonl
data/stores/execution_store.jsonl
data/stores/outcome_store.jsonl
data/stores/missed_trade_store.jsonl
```

## Safety Boundary

Live and limited live requests are blocked by:

```text
STEP172_HOT_PATH_LIVE_EXECUTION_DISABLED
```

## Validation

```text
python -m pytest -q
python run_step172_v5_hot_cold_path_validation.py
```

Expected:

```text
STEP172_V5_HOT_COLD_PATH_VALIDATION_OK
```
