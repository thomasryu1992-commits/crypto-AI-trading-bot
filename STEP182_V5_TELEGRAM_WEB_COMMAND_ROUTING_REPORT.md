# Step182 v5 — Telegram Command Routing + Web Read-Only Panel Integration

## Goal
Connect the Step181 operator command handler to two safe presentation layers:

1. Telegram command routing in dry-run mode.
2. Web read-only panel payloads.

## Added modules

- `src/crypto_ai_system/notify/telegram_command_router.py`
- `src/crypto_ai_system/web/read_only_panel_api.py`
- `run_step182_v5_telegram_web_command_validation.py`
- `tests/test_step182_v5_telegram_web_command_routing.py`

Top-level wrappers were also added under `notify/` and `web/`.

## Safety boundaries

- Telegram commands are routed in dry-run mode only.
- Telegram real send is disabled.
- Web panel is read-only and accepts GET-style payload access only.
- `/reduce` and `/close` are audit/dry-run only.
- `/kill` can only write the local kill-switch flag when explicitly called with `write_allowed=True`.
- No live adapter call is performed.
- No live order is executed.

## Validation

Expected command:

```bash
python run_step182_v5_telegram_web_command_validation.py
```

Expected result:

```text
STEP182_V5_TELEGRAM_WEB_COMMAND_VALIDATION_OK
telegram_real_send: False
live_order_executed: False
```
