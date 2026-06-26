# STEP174 v5 — Shadow Execution + Order Lifecycle

## Purpose

Step174 adds the v5 shadow execution layer on top of the Step173 Hot/Cold Path and Parallel Gate Runner.

The goal is to validate venue-specific payload creation, ACK simulation, order lifecycle transitions, and reconciliation skeletons without sending live orders.

## New Flow

```text
Entry Candidate
→ Parallel Gate Runner
→ ProductionEntryGate compatibility layer
→ OrderIntent
→ ShadowExecutionEngine
→ ShadowExchangeAdapter
→ ACK_SIMULATED
→ FILLED simulation
→ VenueReconciliation
→ OrderLifecycle RECONCILED
→ EventBus publish
→ Cold Path StoreWriterWorker
```

## Added Files

```text
src/crypto_ai_system/execution/order_lifecycle.py
src/crypto_ai_system/execution/order_state_machine.py
src/crypto_ai_system/execution/shadow_exchange_adapter.py
src/crypto_ai_system/execution/shadow_execution_engine.py
src/crypto_ai_system/execution/venue_reconciliation.py
src/crypto_ai_system/execution/order_lifecycle_store.py
run_step174_v5_shadow_execution_validation.py
tests/test_step174_v5_shadow_execution_lifecycle.py
```

Compatibility wrappers were also added under top-level `execution/`.

## Lifecycle States

```text
CREATED
→ VALIDATED
→ ROUTED
→ SHADOW_SENT
→ ACKED_SIMULATED
→ FILLED
→ RECONCILED
```

Failure states are also defined:

```text
FAILED
REJECTED
CANCELLED
TIMEOUT
RECONCILIATION_MISMATCH
```

## Safety Boundary

Step174 remains non-live.

```text
live_order_executed = False
network_send_performed = False
signing_performed = False
ACK is simulated only
```

Live / limited-live order execution is still not implemented.

## EventBus / Cold Path

New event types:

```text
execution.shadow_route_result
order_lifecycle.shadow_result
```

The Cold Path worker now maps lifecycle events into:

```text
data/stores/order_lifecycle_store.jsonl
```

## Validation

```text
python -m pytest -q
→ 97 passed

python run_step174_v5_shadow_execution_validation.py
→ STEP174_V5_SHADOW_EXECUTION_VALIDATION_OK
→ selected_venue: hyperliquid
→ shadow_status: SHADOW_RECONCILED
→ lifecycle_state: RECONCILED
→ live_order_executed: False
```

## Next Step

Step175 should implement the StandX AuthDaemon:

```text
standx_auth_daemon.py
standx_token_cache.py
auth_health_monitor.py
```

StandXAdapter must not refresh JWT inside the adapter. It should read from a token cache only and fail-closed when token TTL is missing or too low.
