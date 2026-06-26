# STEP187 — v5 Venue Control Incident Automation + Recovery Plan Linkage

## Purpose
Step187 connects local venue-control state to incident severity and recovery-plan linkage.

Step185 made `/disable-venue` and `/enable-venue` affect Hot Path routing. Step186 surfaced venue-control state in daily reports, Telegram dry-run summaries, and the read-only web panel. Step187 adds automation that detects when a disabled venue becomes an operational incident.

## Added Behavior

- Detects locally disabled venues.
- Escalates when all venues are disabled.
- Escalates when a venue remains disabled longer than the configured threshold.
- Detects when the selected venue is disabled.
- Produces recovery-plan linkage without executing recovery actions.
- Adds venue-control incident status to:
  - Incident Runbook
  - RecoveryManager plan generation
  - Daily Operation Summary
  - Daily Operation Report
  - Telegram dry-run summary
  - Web read-only panel

## New Files

```text
src/crypto_ai_system/ops/v5_venue_control_incident_automation.py
ops/v5_venue_control_incident_automation.py
run_step187_v5_venue_control_incident_validation.py
tests/test_step187_v5_venue_control_incident_automation.py
STEP187_V5_VENUE_CONTROL_INCIDENT_AUTOMATION_REPORT.md
STEP187_V5_BUILD_VALIDATION.json
```

## Modified Files

```text
src/crypto_ai_system/operator_commands/incident_runbook.py
src/crypto_ai_system/operator_commands/recovery_manager.py
src/crypto_ai_system/operator_commands/read_only_panel.py
src/crypto_ai_system/web/read_only_panel_api.py
src/crypto_ai_system/ops/v5_daily_operation_report.py
src/crypto_ai_system/notify/v5_telegram_summary.py
src/crypto_ai_system/ops/__init__.py
```

## New Output Files

```text
storage/latest/v5_venue_control_incident_status.json
storage/latest/v5_venue_control_recovery_linkage.json
```

## Incident States

```text
NO_VENUE_CONTROL_INCIDENT
VENUE_CONTROL_INCIDENT_MONITORING
VENUE_CONTROL_INCIDENT_DEGRADED
VENUE_CONTROL_INCIDENT_CRITICAL
```

## Safety Boundary

Step187 does not enable venues, execute recovery actions, call venue APIs, send Telegram messages, or place live orders.

```text
live_order_executed = False
real_adapter_call_performed = False
telegram_real_send = False
auto_recovery_execute = False
venue control = local flag only
```

## Validation

```text
python -m pytest -q
→ 156 passed

python run_step187_v5_venue_control_incident_validation.py
→ STEP187_VENUE_CONTROL_INCIDENT_AUTOMATION_OK
```

## Next Step

Step188 should add a v5 Safety Boundary Regression Suite. It should verify that live execution, live adapter calls, automatic recovery, automatic strategy promotion, Telegram real send, and mutating web/Telegram commands remain blocked across the full v5 stack.
