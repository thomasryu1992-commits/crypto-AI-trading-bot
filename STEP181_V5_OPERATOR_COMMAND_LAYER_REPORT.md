# STEP181 — v5 Operator Command Layer

## Goal
Add a safe operator command layer for Telegram/Web read-only control surfaces.

## Scope
Implemented read-only operator commands and dry-run control command handling:

- `/health`
- `/position`
- `/orders`
- `/feedback`
- `/kill`
- `/reduce`
- `/close`

## Safety Boundary
Step181 does not enable live trading.

- live_order_executed = false
- real adapter mutation = false
- Telegram real send = false
- `/reduce` and `/close` are audit/dry-run only
- `/kill` can only write a local kill-switch flag when `write_allowed=true`

## Added Files

- `src/crypto_ai_system/operator_commands/command_schema.py`
- `src/crypto_ai_system/operator_commands/command_handler.py`
- `src/crypto_ai_system/operator_commands/read_only_panel.py`
- `src/crypto_ai_system/operator_commands/kill_switch.py`
- `run_step181_v5_operator_command_validation.py`
- `tests/test_step181_v5_operator_command_layer.py`

## Validation

Expected:

```bash
python -m pytest -q
python run_step181_v5_operator_command_validation.py
```

Output:

```text
STEP181_V5_OPERATOR_COMMAND_VALIDATION_OK
```
