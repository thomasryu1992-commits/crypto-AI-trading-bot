# STEP170 — v4 Production Entry Gate Report

## Purpose

Step170 adds the v4 Production Entry Gate required before any future adapter can receive an `OrderIntent`.

The current system already had ResearchSignal v2 and a Trading Permission Gate, but v4 requires a fuller gate chain that also checks data quality, venue consensus, liquidity, strategy condition, risk, and execution safety.

## Implemented Flow

```text
Entry Candidate
→ DataQualityGate
→ VenueConsensusGate
→ LiquidityGate
→ ResearchSignalGate
→ StrategyConditionGate
→ RiskGuard
→ ExecutionGuard
→ OrderIntent
```

## New Module

```text
src/crypto_ai_system/trading/production_entry_gate.py
```

Top-level compatibility wrapper:

```text
trading/production_entry_gate.py
```

## Gate Responsibilities

### DataQualityGate

Blocks research-only, sample, fallback, mock, synthetic, optional collector, stale, unsupported, or unapproved execution sources from creating an `OrderIntent`.

### VenueConsensusGate

Compares selected venue price with reference venue prices and blocks excessive divergence.

### LiquidityGate

Checks spread, depth, orderbook freshness, valid price snapshot, and venue-level health.

### ResearchSignalGate

Reuses Step163 permission logic:

- `allow_long`
- `allow_short`
- `allow_new_position`
- `risk_level`
- `block_reasons`

### StrategyConditionGate

Enforces v4 strategy policy:

- `LONG_MAIN_PROD` requires regular bullish + close above EMA50 + non-bearish MTF context.
- `SHORT_MAIN_PROD` requires EMA20 rejection and, in live mode, EMA5 < EMA20.
- `LONG_SUPPORT` is not allowed as standalone initial live entry.
- `AGGRESSIVE_LONG_RR` remains paper-only.
- live mode requires `strategy_status = approved_live`.

### RiskGuard

Checks daily loss, open position count, consecutive losses, and leverage caps.

### ExecutionGuard

Checks kill switch, reconciliation mismatch, duplicate candle signal, idempotency, and live operator approval.

## Safety Boundary

Step170 does not place orders. It only creates a `CREATED` `OrderIntent` for future adapters.

## Validation

```text
python -m pytest -q
→ 76 passed

python run_step170_production_entry_gate_validation.py
→ STEP170_PRODUCTION_ENTRY_GATE_VALIDATION_OK
```

## Next Step

Step171 should add:

- `exchange_adapter_base.py`
- `extended_adapter.py`
- `hyperliquid_adapter.py`
- `standx_adapter.py`
- `venue_router.py`

Initial adapter mode should be paper only.
