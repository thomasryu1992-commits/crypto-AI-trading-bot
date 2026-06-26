# Codex Task — Step213 v5 Paper Lifecycle Outcome Store

## Context

The repository should have Step209, Step210, Step211, and Step212 applied.

- Step209 creates the paper observation queue.
- Step210 creates paper signal replay evidence.
- Step211 creates dry-run Paper OrderIntent artifacts.
- Step212 creates local simulated paper order lifecycle events.
- Step213 must consume Step212 lifecycle summaries and create feedback-engine-readable paper outcome evidence.

Step213 must not execute orders, call adapters, call ShadowExecutionEngine, send Telegram messages, call external APIs, enable live trading, or promote strategies.

## Objective

Implement:

```text
Step212 Simulated Paper Order Lifecycle
→ Step213 Paper Lifecycle Outcome Store
```

This step creates outcome evidence only.

## Files to add

```text
src/crypto_ai_system/feedback/paper_lifecycle_outcome_store.py
run_step213_v5_paper_lifecycle_outcome_store.py
tests/test_step213_v5_paper_lifecycle_outcome_store.py
```

## Required behavior

1. Read `storage/latest/step212_simulated_paper_order_lifecycle_latest.json`.
2. If missing, call `execute_simulated_paper_order_lifecycle(root, write_output=True)`.
3. Load lifecycle summaries from `lifecycle_summary_json_path`.
4. Normalize each lifecycle summary into an outcome record.
5. Classify outcome labels:
   - WIN
   - LOSS
   - BREAKEVEN
   - REJECTED
6. Compute lifecycle quality score.
7. Aggregate by observation/candidate.
8. Write:
   - outcome record JSON
   - outcome record JSONL store
   - candidate aggregate JSON
   - candidate aggregate CSV
   - markdown report
   - latest result JSON
9. Include validation with result SHA256.
10. Keep all execution/live side effects disabled.

## Mandatory safety fields

At result level:

```python
outcome_store_created = True
outcome_evidence_store_enabled = True
feedback_engine_input_ready = True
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

At outcome record level:

```python
adapter_called = False
paper_order_submitted = False
paper_order_execution_enabled = False
live_order_executed = False
```

At aggregate level:

```python
promotion_allowed = False
paper_order_execution_enabled = False
live_trading_allowed = False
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
PYTHONPATH=src python run_step213_v5_paper_lifecycle_outcome_store.py
PYTHONPATH=src python -m pytest -q tests/test_step213_v5_paper_lifecycle_outcome_store.py
```

PowerShell:

```powershell
$env:PYTHONPATH="src"
python run_step213_v5_paper_lifecycle_outcome_store.py
python -m pytest -q tests/test_step213_v5_paper_lifecycle_outcome_store.py
```

## Expected runner output

```text
STEP213_V5_PAPER_LIFECYCLE_OUTCOME_STORE_OK
outcome_store_created: True
outcome_evidence_store_enabled: True
feedback_engine_input_ready: True
paper_order_execution_enabled: False
adapter_routing_enabled: False
shadow_execution_enabled: False
live_order_executed: False
telegram_real_send: False
```
