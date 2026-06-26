# Codex Task — Step212 v5 Simulated Paper Order Lifecycle

## Context

The repository should have Step209, Step210, and Step211 applied.

- Step209 creates the paper observation queue.
- Step210 creates replay evidence.
- Step211 creates dry-run Paper OrderIntent artifacts.
- Step212 must consume Step211 dry-run intents and create local simulated paper order lifecycle events.

Step212 must not submit orders, call VenueRouter, call ExchangeAdapter, call ShadowExecutionEngine, send Telegram messages, call external APIs, or enable live trading.

## Objective

Implement:

```text
Step211 Dry-Run Paper OrderIntent
→ Step212 Simulated Paper Order Lifecycle
```

The lifecycle is local simulation only:

```text
SIMULATED_SUBMIT
→ SIMULATED_ACK
→ SIMULATED_FILL
→ SIMULATED_CLOSE
```

## Files to add

```text
src/crypto_ai_system/execution/simulated_paper_order_lifecycle.py
run_step212_v5_simulated_paper_order_lifecycle.py
tests/test_step212_v5_simulated_paper_order_lifecycle.py
```

## Required behavior

1. Read `storage/latest/step211_paper_execution_dry_run_bridge_latest.json`.
2. If missing, call `execute_paper_execution_dry_run_bridge(root, write_output=True)`.
3. Load Step211 dry-run intents from `dry_run_intents_path`.
4. For each intent:
   - validate required fields
   - create deterministic simulated_order_id
   - create lifecycle events
   - create final summary
5. Write:
   - lifecycle event JSON
   - lifecycle event JSONL
   - summary JSON
   - summary CSV
   - markdown report
   - latest result JSON
6. Include validation with result SHA256.
7. Keep all adapter/live side effects disabled.

## Mandatory safety fields

At result level:

```python
paper_order_lifecycle_simulation_enabled = True
paper_order_execution_enabled = False
paper_trade_execution_enabled = False
adapter_routing_enabled = False
shadow_execution_enabled = False
auto_strategy_promotion = False
external_api_call_performed = False
live_order_executed = False
real_adapter_call_performed = False
telegram_real_send = False
production_cutover_executable = False
live_mode_enable_allowed = False
```

At lifecycle event level:

```python
adapter_called = False
real_exchange_order_id = ""
paper_order_submitted = False
live_order_executed = False
```

## Do not do

- Do not call VenueRouter.
- Do not call ExchangeAdapter.
- Do not call ShadowExecutionEngine.
- Do not submit paper orders.
- Do not call external APIs.
- Do not send Telegram.
- Do not modify production config.
- Do not promote strategy versions.

## Validation commands

Bash:

```bash
PYTHONPATH=src python run_step212_v5_simulated_paper_order_lifecycle.py
PYTHONPATH=src python -m pytest -q tests/test_step212_v5_simulated_paper_order_lifecycle.py
```

PowerShell:

```powershell
$env:PYTHONPATH="src"
python run_step212_v5_simulated_paper_order_lifecycle.py
python -m pytest -q tests/test_step212_v5_simulated_paper_order_lifecycle.py
```

## Expected runner output

```text
STEP212_V5_SIMULATED_PAPER_ORDER_LIFECYCLE_OK
paper_order_lifecycle_simulation_enabled: True
paper_order_execution_enabled: False
adapter_routing_enabled: False
shadow_execution_enabled: False
live_order_executed: False
telegram_real_send: False
```
