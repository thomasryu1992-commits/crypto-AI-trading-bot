# Step171 — Execution Adapter Base + Paper Multi-Venue

## Purpose

Step171 implements the first v4 execution-adapter layer after the Production Entry Gate.

The goal is not live execution. The goal is to prove that a Step170 `OrderIntent` can be routed to one of the three approved venues through a common adapter interface in **paper-only mode**.

Approved venues:

- Extended
- Hyperliquid
- StandX

## Added Modules

```text
src/crypto_ai_system/execution/exchange_adapter_base.py
src/crypto_ai_system/execution/extended_adapter.py
src/crypto_ai_system/execution/hyperliquid_adapter.py
src/crypto_ai_system/execution/standx_adapter.py
src/crypto_ai_system/execution/venue_router.py
```

Compatibility wrappers were also added under:

```text
execution/exchange_adapter_base.py
execution/extended_adapter.py
execution/hyperliquid_adapter.py
execution/standx_adapter.py
execution/venue_router.py
```

## Adapter Interface

Every venue adapter now exposes the same method surface:

```python
get_market_snapshot(symbol)
get_orderbook(symbol, depth=20)
get_funding(symbol)
get_position(symbol)
get_open_orders(symbol)
place_order(order_intent)
cancel_order(order_id)
reduce_position(symbol, qty)
close_position(symbol)
reconcile(order_id, position_id=None)
```

## Step171 Safety Rules

- Only `paper` / `paper_forward` mode is allowed.
- `live`, `limited_live`, and real order requests are blocked.
- `live_order_executed` must always be `False`.
- Step171 adapters simulate ACK/fill locally.
- StandX paper routing still checks DUSD risk fields and blocks unsafe DUSD conditions.

## Routing Flow

```text
OrderIntent
→ VenueRouter
→ Selected Paper Adapter
→ PAPER_FILLED / PAPER_REJECTED
→ Paper Reconciliation
```

## New Runner

```bash
python run_step171_paper_multi_venue_validation.py
```

Expected output:

```text
STEP171_PAPER_MULTI_VENUE_VALIDATION_OK
selected_venue: hyperliquid
paper_status: PAPER_FILLED
live_order_executed: False
```

## Validation

```text
python -m pytest -q
→ 82 passed
```

Runner checks:

```text
python run_step171_paper_multi_venue_validation.py
→ OK

python run_step170_production_entry_gate_validation.py
→ OK

python run_step169_research_signal_venue_validation.py
→ OK

python run_step168_venue_foundation_validation.py
→ OK
```

## Next Step

Step172 should implement Shadow Execution + Order Lifecycle:

```text
CREATED
→ VALIDATED
→ PAPER_SENT
→ SHADOW_SENT
→ ACKED
→ PARTIALLY_FILLED
→ FILLED
→ RECONCILED
→ FAILED
```

Required modules:

```text
order_lifecycle.py
order_state_machine.py
venue_reconciliation.py
shadow_execution_engine.py
```
