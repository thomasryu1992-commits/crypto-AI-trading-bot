# STEP175 — v5 StandX AuthDaemon

## Purpose

Step175 adds the StandX AuthDaemon foundation required by the v5 Hot/Cold Path execution architecture.

The key design rule is that `StandXAdapter` must not refresh JWTs inside the Hot Path. Token refresh belongs to a separate AuthDaemon. The adapter reads a token cache in read-only mode and fails closed when no usable token is available.

## Added files

- `src/crypto_ai_system/auth/standx_token_cache.py`
- `src/crypto_ai_system/auth/standx_auth_daemon.py`
- `src/crypto_ai_system/auth/auth_health_monitor.py`
- `src/crypto_ai_system/auth/__init__.py`
- `auth/standx_token_cache.py`
- `auth/standx_auth_daemon.py`
- `auth/auth_health_monitor.py`
- `run_step175_v5_standx_auth_validation.py`
- `tests/test_step175_v5_standx_auth_daemon.py`

## Modified files

- `src/crypto_ai_system/execution/standx_adapter.py`
- `src/crypto_ai_system/execution/shadow_exchange_adapter.py`
- `src/crypto_ai_system/venue/venue_health_gate.py`
- `src/crypto_ai_system/config.py`
- `config/settings.yaml`
- `.env.example`

## Behavior

- `StandXAuthDaemon` owns refresh behavior.
- `StandXTokenCache` stores token, expiry, TTL, and order usability.
- `StandXAdapter` never refreshes JWT.
- `ShadowExchangeAdapter` never refreshes JWT.
- If StandX auth is required and no usable token exists, the order is fail-closed.
- `VenueHealthGate` now includes StandX auth health when selected venue is StandX.
- Default config keeps StandX auth disabled until real credentials and a token provider are added.

## Safety boundaries

- No live order execution is added.
- No network order send is added.
- No signing is performed.
- Auth refresh is separated from adapters.
- Missing/expired/low-TTL token blocks StandX order flow.

## Validation

```bash
python -m pytest -q
# 104 passed

python run_step175_v5_standx_auth_validation.py
# STEP175_STANDX_AUTH_VALIDATION_OK
# missing_token_blocked: True
# daemon_status: AUTH_TOKEN_REFRESHED
# valid_auth_healthy: True
# live_order_executed: False
```

## Next step

Step176 should implement Live Learning Stores:

- Signal Store
- Decision Store
- Execution Store
- Outcome Store
- Missed Trade Store

These stores should be written by Cold Path workers, not by the Hot Path trading thread.
