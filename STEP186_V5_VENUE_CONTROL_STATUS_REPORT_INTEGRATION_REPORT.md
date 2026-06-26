# Step186 v5 — Venue Control Status Report Integration

## Goal

Step186 connects the local venue control flags from Step184/185 into the daily operation report, Telegram dry-run summary, and Web read-only panel.

## Added

- `src/crypto_ai_system/ops/v5_venue_control_status.py`
- `ops/v5_venue_control_status.py`
- `run_step186_v5_venue_control_status_report_validation.py`
- `tests/test_step186_v5_venue_control_status_report.py`

## Modified

- `src/crypto_ai_system/ops/v5_daily_operation_report.py`
- `src/crypto_ai_system/ops/v5_daily_operation_with_report.py`
- `src/crypto_ai_system/notify/v5_telegram_summary.py`
- `src/crypto_ai_system/operator_commands/read_only_panel.py`
- `src/crypto_ai_system/web/read_only_panel_api.py`

## Behavior

Daily report now includes:

- Venue Control Status
- Disabled Venues
- Enabled Venues
- Selected Venue Disabled
- Local Control Only

Telegram dry-run summary now includes a `[Venue Control]` section.

Web read-only panel now exposes:

- `/api/venue-control`
- `venue_control` inside dashboard payload

## Safety Boundary

- No live order execution
- No real adapter call
- Venue control remains local-flag only
- Telegram remains dry-run
