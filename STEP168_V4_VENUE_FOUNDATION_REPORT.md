# STEP168 — v4 Venue Schema + Source Policy Foundation

## Goal
Align the Step167 system with the v4 development flow by adding a venue-aware foundation before building multi-venue paper, shadow, or limited-live execution.

Step167 remains preserved as the Ops Safety Base:

- ResearchSignal v2
- Trading Permission Gate
- Permission Audit Log
- Paper Risk-Level Report
- Telegram dry-run and send approval gate
- Production readiness and cutover checklist

Step168 adds the first v4 execution foundation layer:

```text
Venue Schema
+ Source Policy
+ Venue Health
+ DUSD Status
+ Symbol Mapping
```

## Added Modules

```text
src/crypto_ai_system/venue/__init__.py
src/crypto_ai_system/venue/venue_symbol_mapping.py
src/crypto_ai_system/venue/venue_market_snapshot_schema.py
src/crypto_ai_system/venue/dusd_status_schema.py
src/crypto_ai_system/venue/source_policy.py
src/crypto_ai_system/venue/venue_health_monitor.py
run_step168_venue_foundation_validation.py
tests/test_step168_v4_venue_foundation.py
```

## Updated Modules

```text
src/crypto_ai_system/data/data_source_policy.py
src/crypto_ai_system/data/symbol_mapper.py
src/crypto_ai_system/config.py
config/settings.yaml
.env.example
README.md
CRYPTO_AI_SYSTEM_MASTER_CONTEXT.md
```

## New v4 Venue Scope

Only these three execution venues are supported:

```text
extended
hyperliquid
standx
```

Generic CCXT execution is not added as the main path.

## New Symbol Mapping

Canonical symbol:

```text
BTC-PERP
```

Venue mapping:

```text
Extended     → BTC-USD, settlement USDC
Hyperliquid  → BTC, settlement USDC
StandX       → BTC-USD, settlement DUSD
```

## New Venue Market Snapshot Schema

Standardized fields:

```text
venue
canonical_symbol
execution_symbol
data_source
mark_price
index_price
mid_price
bid_price
ask_price
spread_bps
funding_rate
orderbook depth
source_freshness_sec
websocket_lag_sec
last_trade_age_sec
orderbook_age_sec
venue_live_allowed
```

StandX also supports:

```text
dusd_peg_deviation
dusd_available_balance
dusd_liquidity_status
dusd_margin_mode
```

## Source Policy Rules

The following sources can support research/backtest but cannot create live OrderIntent:

```text
Price CSV
TradingView CSV
sample data
fallback data
synthetic/mock data
optional research collectors
```

Optional research collectors include:

```text
Binance Futures
Coin Metrics
DefiLlama
Farside
Coinalyze
```

Live OrderIntent creation requires:

```text
source in {extended_live, hyperliquid_live, standx_live}
venue in {extended, hyperliquid, standx}
venue_live_allowed == true
data_fresh == true
reconciliation_ok == true
kill_switch_active == false
not sample/fallback/synthetic
```

## Venue Health Rules

Venue health now checks:

```text
source freshness
orderbook age
websocket lag
last trade age
spread
depth
valid mark/index/mid price
sample/fallback/synthetic source
StandX DUSD risk
```

Block reasons include:

```text
VENUE_STALE
ORDERBOOK_STALE
WEBSOCKET_LAG_TOO_HIGH
LAST_TRADE_STALE
SPREAD_TOO_WIDE
DEPTH_INSUFFICIENT
INVALID_PRICE_SNAPSHOT
DUSD_RISK
RESEARCH_ONLY_SOURCE_CANNOT_CREATE_ORDER_INTENT
VENUE_LIVE_NOT_APPROVED
RECONCILIATION_MISMATCH
KILL_SWITCH_ACTIVE
```

## Validation

```text
python -m pytest -q
→ 68 passed

python run_step168_venue_foundation_validation.py
→ STEP168_VENUE_FOUNDATION_VALIDATION_OK
→ live_source_policy_passed: True
```

Backward compatibility checks:

```text
python run_step167_telegram_approval_validation.py
→ OK

python run_step165_daily_operation.py
→ OK
```

## Next Step

Step169 should extend ResearchSignal v2 with venue-aware execution fields:

```text
preferred_venue
backup_venue
venue_rank
venue_health_score
exchange_execution_score
venue_block_reasons
```

Step168 does not place live orders and does not implement adapters yet. It only creates the v4 venue-aware foundation required before multi-venue paper/shadow execution.
