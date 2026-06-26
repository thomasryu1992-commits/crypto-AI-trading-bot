# Step185 v5 Venue Control Gate Integration Report

## Purpose

Step185 connects the local venue control flags created in Step184 to the actual v5 execution path.

The goal is to ensure that when an operator disables a venue, that venue is removed from Hot Path eligibility, VenueHealthGate evaluation, and VenueRouter routing decisions.

## Implemented Changes

### New module

- `src/crypto_ai_system/venue/venue_control_gate.py`
- `venue/venue_control_gate.py`

### Modified modules

- `src/crypto_ai_system/venue/venue_health_gate.py`
- `src/crypto_ai_system/execution/venue_router.py`
- `src/crypto_ai_system/runtime/parallel_gate_runner.py`
- `src/crypto_ai_system/runtime/gate_timeout_policy.py`
- `src/crypto_ai_system/config.py`
- `config/settings.yaml`
- `.env.example`

### New validation and tests

- `run_step185_v5_venue_control_gate_validation.py`
- `tests/test_step185_v5_venue_control_gate_integration.py`
- `STEP185_V5_BUILD_VALIDATION.json`

## Behavior

### VenueControlGate

Reads:

- `storage/latest/venue_control_status.json`

Blocks:

- selected venue disabled by operator
- all candidate venues disabled
- corrupt venue control file, fail-closed
- unsupported venue

### VenueHealthGate integration

VenueHealthGate now includes local venue control status.

If selected venue is disabled locally, the gate fails with:

- `VENUE_DISABLED_BY_OPERATOR`

### VenueRouter integration

VenueRouter now skips disabled venues.

Example:

- preferred venue: `hyperliquid`
- backup venue: `extended`
- operator disables `hyperliquid`
- route result selects `extended`

If all candidate venues are disabled, routing is blocked with:

- `ROUTE_BLOCKED_BY_VENUE_CONTROL`
- `ALL_CANDIDATE_VENUES_DISABLED_BY_OPERATOR`

### Hot Path integration

ParallelGateRunner now includes VenueControlGate in the parallel gate group.

Parallel group:

- DataQualityGate
- LiquidityGate
- ResearchSignalGate
- VenueControlGate
- VenueHealthGate

If selected venue is disabled, HotPathOrderService blocks before OrderIntent routing.

## Safety Boundary

Step185 does not enable live execution.

- `live_order_executed = False`
- `real_adapter_call_performed = False`
- venue control is local flag only
- no venue API call is made
- no live adapter is enabled

## Validation Results

```text
python -m pytest -q
→ 148 passed

python run_step185_v5_venue_control_gate_validation.py
→ STEP185_VENUE_CONTROL_GATE_VALIDATION_OK
→ disabled_venues: ['hyperliquid']
→ router_selected_venue: extended
→ hot_path_status: HOT_PATH_BLOCKED_BY_PARALLEL_GATE
→ live_order_executed: False
```

## Next Step

Step186 should connect incident recovery and venue control state to the daily operation report and Telegram/Web command summaries.

Recommended Step186:

- add venue control status to v5 daily operation summary
- add disabled venue list to Telegram dry-run report
- add recovery/incident status to operator dashboard payload
- add alerts when all venues are disabled
- add health degradation when preferred venue is disabled
