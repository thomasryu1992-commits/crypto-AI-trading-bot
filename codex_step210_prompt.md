# Codex Task — Step210 v5 Paper Signal Replay / Forward Observation Runner

## Context

The repository has advanced through:

- Step207: Expanded OOS validation
- Step208: Paper Trading Candidate Registry
- Step209: Paper Observation Queue

Step210 must consume Step209 queue items and replay their signals on local BTC price CSV data. It must not create paper orders, call exchange adapters, send Telegram messages, or enable live trading.

## Objective

Implement:

```text
Step209 Paper Observation Queue
→ Step210 Paper Signal Replay / Forward Observation Runner
```

This step creates replay evidence only.

## Files to add

```text
src/crypto_ai_system/backtest/paper_signal_replay.py
run_step210_v5_paper_signal_replay.py
tests/test_step210_v5_paper_signal_replay.py
```

## Existing helpers to reuse

Reuse from `crypto_ai_system.backtest.strategy_matrix_execution`:

```python
_load_price_frame
_price_structure_signal
_permission_gate_allows
_simulate_trade
_compute_metrics
MAX_HOLD_BARS
```

## Required behavior

1. Read `storage/latest/step209_paper_observation_queue_latest.json`.
2. If missing, call `execute_paper_observation_queue(root, write_output=True)`.
3. Replay only queue items with:
   - `PAPER_OBSERVATION_READY`
   - `PAPER_OBSERVATION_WATCHLIST`
4. For each eligible item:
   - load timeframe price CSV
   - scan price rows
   - apply `_price_structure_signal`
   - if `permission_mode == research_signal_v2_permission_gate`, apply `_permission_gate_allows`
   - run `_simulate_trade`
   - write replay events
   - compute summary metrics
5. Generate:
   - replay event JSON
   - summary JSON
   - summary CSV
   - markdown report
   - latest result JSON
6. Include result hash validation.
7. Keep all execution/live side effects disabled.

## Mandatory safety fields

Set these at result level:

```python
paper_order_execution_enabled = False
paper_trade_execution_enabled = False
auto_strategy_promotion = False
external_api_call_performed = False
live_order_executed = False
real_adapter_call_performed = False
telegram_real_send = False
production_cutover_executable = False
live_mode_enable_allowed = False
```

Also ensure each summary has:

```python
paper_order_execution_enabled = False
paper_trade_execution_enabled = False
promotion_allowed = False
live_trading_allowed = False
```

## Validation commands

Bash:

```bash
PYTHONPATH=src python run_step210_v5_paper_signal_replay.py
PYTHONPATH=src python -m pytest -q tests/test_step210_v5_paper_signal_replay.py
```

PowerShell:

```powershell
$env:PYTHONPATH="src"
python run_step210_v5_paper_signal_replay.py
python -m pytest -q tests/test_step210_v5_paper_signal_replay.py
```

## Expected runner output

```text
STEP210_V5_PAPER_SIGNAL_REPLAY_OK
paper_order_execution_enabled: False
paper_trade_execution_enabled: False
auto_strategy_promotion: False
external_api_call_performed: False
live_order_executed: False
telegram_real_send: False
```

## Do not do

- Do not call VenueRouter.
- Do not call ExchangeAdapter.
- Do not call ShadowExecutionEngine.
- Do not create paper OrderIntent.
- Do not send Telegram.
- Do not call external APIs.
- Do not modify production config.
- Do not promote strategy versions.
