# STEP184 v5 — Incident Runbook + Recovery Command Layer

## Goal
Add incident diagnosis, recovery planning, local resume, and venue enable/disable commands on top of Step183 operator access control.

## Added
- IncidentRunbook
- RecoveryManager
- VenueControlStore
- /incident
- /recover
- /resume
- /disable-venue
- /enable-venue

## Safety Boundary
- No live order execution
- No real adapter call
- No Telegram real send
- Recovery commands generate plans or local flags only
- Venue enable/disable writes local control flags only

## Validation
Run:

```bash
python run_step184_v5_incident_recovery_validation.py
python -m pytest -q
```
