# Step169 — ResearchSignal v2 Venue Extension

## Purpose

Step169 extends ResearchSignal v2 with venue-aware execution context required by the v4 development flow.

The system still does not place live orders. This step only enriches ResearchSignal and the Trading Bot permission payload with venue ranking and venue block reasons so the next Production Entry Gate step can make venue-aware decisions.

## Added Fields

ResearchSignal now includes:

- `preferred_venue`
- `backup_venue`
- `venue_rank`
- `venue_health_score`
- `exchange_execution_score`
- `venue_block_reasons`
- `venue_execution_allowed`
- `venue_context`

`trade_permission` now also carries:

- `preferred_venue`
- `backup_venue`
- `venue_rank`
- `venue_health_score`
- `exchange_execution_score`
- `venue_execution_allowed`
- `venue_block_reasons`

## Venue Block Reasons

Step169 supports venue-aware block reasons such as:

- `VENUE_STALE`
- `ORDERBOOK_STALE`
- `WEBSOCKET_LAG_TOO_HIGH`
- `LAST_TRADE_STALE`
- `SPREAD_TOO_WIDE`
- `DEPTH_INSUFFICIENT`
- `PRICE_DIVERGENCE`
- `DUSD_RISK`
- `RECONCILIATION_MISMATCH`
- `KILL_SWITCH_ACTIVE`
- `VENUE_LIVE_NOT_APPROVED`
- `UNSUPPORTED_EXECUTION_VENUE`

## Important Policy

Step169 does not replace the current Trading Permission Gate.

It only adds venue context. The current permission gate remains active and will be upgraded into a full Production Entry Gate in Step170.

If venue health data is provided and every venue is blocked, ResearchSignal now blocks new position creation with:

- `NO_ELIGIBLE_EXECUTION_VENUE`

If no venue data is provided, the system does not hard-block by default. This preserves backward compatibility for research-only and local validation flows.

## New Files

- `src/crypto_ai_system/venue/research_signal_venue_context.py`
- `run_step169_research_signal_venue_validation.py`
- `tests/test_step169_research_signal_venue_extension.py`

## Modified Files

- `src/crypto_ai_system/venue/__init__.py`
- `src/crypto_ai_system/research/research_signal.py`
- `src/crypto_ai_system/research/research_signal_builder.py`
- `src/crypto_ai_system/trading/permission_gate.py`
- `tests/test_step162_feature_store_signal.py`

## Validation

```text
python -m pytest -q
72 passed
```

Runner checks:

```text
python run_step169_research_signal_venue_validation.py
→ STEP169_RESEARCH_SIGNAL_VENUE_VALIDATION_OK
→ preferred_venue: hyperliquid
→ backup_venue: extended

python run_step168_venue_foundation_validation.py
→ STEP168_VENUE_FOUNDATION_VALIDATION_OK

python run_step167_telegram_approval_validation.py
→ STEP167_TELEGRAM_APPROVAL_VALIDATION_OK
```

## Next Step

Step170 should upgrade the current permission gate into the full v4 Production Entry Gate:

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
