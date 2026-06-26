# Codex Task — Step211 v5 Paper Execution Dry-Run Bridge

## Context

The repository should have Step209 and Step210 applied.

- Step209 creates the paper observation queue.
- Step210 replays eligible paper observation candidates on local BTC price CSV data.
- Step211 must consume Step210 replay evidence and create dry-run Paper OrderIntent artifacts.

Step211 must not submit orders, call VenueRouter, call ExchangeAdapter, call ShadowExecutionEngine, send Telegram messages, call external APIs, or enable live trading.

## Objective

Implement:

```text
Step210 Paper Signal Replay
→ Step211 Paper Execution Dry-Run Bridge
```

This step creates dry-run order-intent artifacts only.

## Files to add

```text
src/crypto_ai_system/execution/paper_execution_dry_run_bridge.py
run_step211_v5_paper_execution_dry_run_bridge.py
tests/test_step211_v5_paper_execution_dry_run_bridge.py
```

## Required behavior

1. Read `storage/latest/step210_paper_signal_replay_latest.json`.
2. If missing, call `execute_paper_signal_replay(root, write_output=True)`.
3. Load Step210 replay events from `replay_events_path`.
4. Use eligible replay summaries:
   - `PAPER_REPLAY_REVIEW_ONLY`
   - `PAPER_REPLAY_WATCHLIST`
5. Build dry-run Paper OrderIntent artifacts from replay events.
6. Generate deterministic idempotency keys.
7. Limit dry-run intents per candidate to avoid oversized artifacts.
8. Write:
   - intent JSON
   - summary JSON
   - summary CSV
   - markdown report
   - latest result JSON
9. Include validation with result SHA256.
10. Keep all execution/live side effects disabled.

## Mandatory safety fields

At result level:

```python
paper_order_execution_enabled = False
paper_trade_execution_enabled = False
adapter_routing_enabled = False
shadow_execution_enabled = False
order_lifecycle_simulation_enabled = False
auto_strategy_promotion = False
external_api_call_performed = False
live_order_executed = False
real_adapter_call_performed = False
telegram_real_send = False
production_cutover_executable = False
live_mode_enable_allowed = False
```

At dry-run intent level:

```python
execution_allowed = False
paper_order_created = False
paper_order_submitted = False
paper_order_execution_enabled = False
adapter_routing_enabled = False
live_order_executed = False
```

## Do not do

- Do not call VenueRouter.
- Do not call ExchangeAdapter.
- Do not call ShadowExecutionEngine.
- Do not simulate fills.
- Do not submit paper orders.
- Do not send Telegram.
- Do not call external APIs.
- Do not modify production config.
- Do not promote strategy versions.

## Validation commands

Bash:

```bash
PYTHONPATH=src python run_step211_v5_paper_execution_dry_run_bridge.py
PYTHONPATH=src python -m pytest -q tests/test_step211_v5_paper_execution_dry_run_bridge.py
```

PowerShell:

```powershell
$env:PYTHONPATH="src"
python run_step211_v5_paper_execution_dry_run_bridge.py
python -m pytest -q tests/test_step211_v5_paper_execution_dry_run_bridge.py
```

## Expected runner output

```text
STEP211_V5_PAPER_EXECUTION_DRY_RUN_BRIDGE_OK
paper_order_execution_enabled: False
paper_trade_execution_enabled: False
adapter_routing_enabled: False
shadow_execution_enabled: False
order_lifecycle_simulation_enabled: False
live_order_executed: False
telegram_real_send: False
```
