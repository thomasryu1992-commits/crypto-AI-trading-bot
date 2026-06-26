# Crypto AI System - Step150 Spreadsheet-First Guarded Package

This package is a guarded crypto research + paper trading + live-shadow system.

## Current Status

This is **not** a live trading bot.

It is a Step150 package with:

- Spreadsheet-first operational storage
- Latest JSON cache
- Local CSV backup
- Spreadsheet retry queue
- Synthetic/fallback data trading block
- Data health checks
- Research scoring and decision engine
- Trading signal engine
- ATR stop loss with min/max BPS guard
- Position sizing by risk
- Conservative paper engine
- Time-based risk guard
- Research-trading bridge policy v2
- Order state machine
- Idempotency key and client order ID
- Retry/reconciliation policy scaffold
- Shadow-only order executor
- Testnet executor skeleton
- Live executor intentionally disabled
- Limited live readiness report
- Safety test suite
- Paper forward test runner

## Quick Start

```powershell
copy .env.example .env
python -m pip install -r requirements.txt
python run_step150_validation.py
```

## Main Commands

```powershell
python run_full_cycle.py
python run_operational_dry_run.py
python run_spreadsheet_sync.py
python run_limited_live_readiness_report.py
python run_step150_safety_tests.py
python run_step150_forward_test.py --iterations 7
python run_step150_validation.py
```

## Storage Policy

```text
Spreadsheet / local CSV = operational history
storage/latest/*.json = latest state cache
storage/backup/spreadsheet/*.csv = local backup
storage/queue/spreadsheet_retry_queue.jsonl = retry queue
storage/logs/event_log.jsonl = event log
```

## Safety

Real exchange orders are blocked by default. The live executor raises `NotImplementedError`.
Testnet execution is also guarded until `ENABLE_TESTNET_ORDERS=true` and signed order logic is explicitly implemented.


---

# Crypto AI System Step1~157E Extended Merged Full

This package uses the original `crypto_ai_system.zip` as the base and merges the Extended Step151E~157E roadmap into it.

## What is preserved

- Legacy research bot, knowledge base, knowledge engine, research decision flow
- Raw data storage and market context builders
- Trading bot, paper watch, regression/forward-test scaffolding
- Execution guard, risk guard, order state, reconciliation, mock/testnet skeletons
- Spreadsheet-first integrations, retry queue, local CSV backup, Telegram dry-run flow
- Step80/120/130/150 validation assets and review artifacts

## What is added

- `src/crypto_ai_system/` Extended adapter package
- Extended market identity: `BTC-PERP` canonical symbol, `BTC-USD` exchange market, `USD` quote, `USDC` settlement
- Extended raw collector, feature store, market regime, score engine, backtest, exit policy, parameter sweep
- Step151E, Step152E, Step154E, Step157E runners
- Extended validation runner

## Safety

- `LIVE_TRADING_ENABLED=false`
- `TESTNET_SIGNED_ORDER_ENABLED=false`
- No real service account JSON is included. Use `secrets/google_service_account.example.json` as a template.

## Main validation commands

```bash
python run_step150_validation.py
python run_step157e_full_validation.py
```

## Extended commands

```bash
python run_step151e_extended_market_check.py
python run_step152e_build_extended_features.py
python run_step154e_extended_backtest.py
python run_step157e_parameter_sweep.py
```

## Notes

Binance-specific modules are retained for backward compatibility and historical tests, but Extended is now the default path through `.env.example`, `config/settings.py`, and `config/settings.yaml`. Coinalyze remains available as an optional auxiliary derivatives data source.

---

## Step161 - Additional BTC Data Collection Layer

This package now includes the additional BTC data collection layer for Binance Futures Public API, Coin Metrics exchange flow, Farside BTC ETF flow CSV ingestion, and DefiLlama stablecoin liquidity.

Run the additional collector only:

```bash
python run_additional_data_collector.py
```

Run full raw-to-research validation with additional data:

```bash
python run_step161_extra_data_validation.py
```

Main outputs:

```text
storage/latest/additional_data_snapshot.json
storage/latest/additional_feature_snapshot.json
storage/features/binance_derivatives_features.csv
storage/features/exchange_flow_features.csv
storage/features/etf_flow_features.csv
storage/features/stablecoin_liquidity_features.csv
```

ETF flow v1 uses manual CSV ingestion. Copy the example file and update it:

```bash
cp data/raw/etf/farside_btc_etf_flow.csv.example data/raw/etf/farside_btc_etf_flow.csv
```

ResearchSignal was upgraded to `research_signal_v2_extra_data` with separate score components for derivatives, exchange flow, ETF flow, and stablecoin liquidity.


## Step162 — Feature Store + ResearchSignal v2

Step162 connects the extra data collection layer to the Research Bot feature pipeline.

New outputs:

- `storage/features/extra_derivatives_features.csv`
- `storage/features/exchange_flow_features.csv`
- `storage/features/etf_flow_features.csv`
- `storage/features/stablecoin_liquidity_features.csv`
- `storage/features/research_feature_matrix.csv`

Core logic:

```text
Price Direction
+ Derivatives Positioning
+ Exchange Flow
+ ETF Flow
+ Stablecoin Liquidity
= ResearchSignal v2
```

ResearchSignal now includes `trade_permission`:

- `allow_long`
- `allow_short`
- `allow_new_position`
- `risk_level: normal / reduced / blocked`

Run validation:

```bash
PYTHONPATH=src:. python run_step162_feature_research_validation.py
PYTHONPATH=src:. pytest -q
```

Step163 should connect `ResearchSignal.trade_permission` directly to the Trading Bot permission gate.


## Step163 — Trading Bot Permission Gate

Step163 connects ResearchSignal v2 `trade_permission` directly to the Trading Bot.

The Trading Bot now checks `allow_long`, `allow_short`, `allow_new_position`, and `risk_level` before opening a paper trade candidate.

Risk behavior:

- `normal`: full-size candidate allowed
- `reduced`: candidate allowed with reduced position size
- `blocked`: new position blocked

Key env values:

```env
USE_RESEARCH_SIGNAL_GATE=true
RISK_LEVEL_REDUCED_POSITION_MULTIPLIER=0.50
RISK_LEVEL_BLOCKED_POSITION_MULTIPLIER=0.00
```

Validation:

```bash
python -m pytest -q
python run_step162_feature_research_validation.py
python run_trading_cycle.py
```

## Step164 — Permission Audit / Telegram / Paper Risk-Level Report

Step164 adds observability after the ResearchSignal v2 permission gate.

New outputs:

- `storage/logs/permission_gate_audit.jsonl`
- `storage/latest/permission_gate_audit_latest.json`
- `storage/latest/paper_risk_level_report.json`

Run validation:

```bash
python -m pytest -q
python run_step164_permission_telegram_validation.py
python run_trading_cycle.py
```

Telegram daily summaries now include trade permission fields:

- Gate applied
- Allow long / allow short / allow new position
- Risk level: normal / reduced / blocked
- Position size multiplier
- Block reasons
- Risk warnings
- Paper risk-level attempt counts

Next step: Step165 should connect the upgraded Telegram message to the scheduler and validate a full daily dry-run flow.


## Step165 — Telegram Dry-Run / Scheduler / Daily Operation Flow

Step165 connects the upgraded Telegram message to a safe daily operation runner and scheduler plan.

New outputs:

- `storage/latest/daily_operation_result.json`
- `storage/latest/scheduler_plan.json`
- `storage/latest/scheduler_health_result.json`
- `storage/latest/telegram_delivery_latest.json`
- `storage/telegram_daily_report_delivery_result.json`

Default delivery is safe:

```env
TELEGRAM_DELIVERY_MODE=dry_run
TELEGRAM_DRY_RUN=true
SCHEDULER_ENABLED=false
```

Run validation:

```bash
python -m pytest -q
python run_step165_scheduler_validation.py
python run_step165_daily_operation.py
```

Use `TELEGRAM_DELIVERY_MODE=send` only after `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` are configured and the dry-run preview looks correct.

## Step166 — Production Readiness / Recovery / Alert Dry-Run

Step166 adds production-readiness checks after the daily operation flow.

New outputs:

- `storage/latest/production_readiness_result.json`
- `storage/latest/scheduler_failure_alert_payload.json`

The checker validates:

- Required daily-operation output files exist
- Required outputs are not stale
- Telegram daily message has enough content and required sections
- Required daily-operation steps did not fail
- A recovery plan exists when something is missing or unhealthy
- Scheduler failure alert payload is generated in dry-run mode

Safe defaults:

```env
PRODUCTION_READINESS_ENABLED=true
PRODUCTION_MAX_OUTPUT_AGE_MINUTES=180
TELEGRAM_MIN_MESSAGE_LENGTH=80
TELEGRAM_REQUIRED_PHRASES=BTC,Trade Permission,Risk Level
SCHEDULER_FAILURE_ALERT_MODE=dry_run
```

Run validation:

```bash
python -m pytest -q
python run_step166_production_readiness_validation.py
python run_step166_daily_operation_production_check.py
```

Step166 does not send failure alerts automatically. It writes a dry-run alert payload first. Actual alert delivery should only be enabled after the daily dry-run output looks correct.

## Step167 — Telegram Send Approval / Production Cutover Checklist

Step167 adds a manual approval gate before any real Telegram send and a production cutover checklist before changing scheduler or delivery settings.

New outputs:

- `storage/latest/telegram_send_approval_status.json`
- `storage/latest/production_cutover_checklist.json`

Safe defaults:

```env
TELEGRAM_DELIVERY_MODE=dry_run
TELEGRAM_SEND_APPROVED=false
TELEGRAM_SEND_APPROVAL_REQUIRED_PHRASE=APPROVE_TELEGRAM_SEND
TELEGRAM_SEND_APPROVAL_PHRASE=
TELEGRAM_SEND_REQUIRE_PRODUCTION_READY=true
PRODUCTION_CUTOVER_TARGET=telegram_send
```

Actual Telegram send is blocked unless all of the following are true:

- `TELEGRAM_DELIVERY_MODE=send`
- `TELEGRAM_ENABLED=true`
- `TELEGRAM_BOT_TOKEN` is present
- `TELEGRAM_CHAT_ID` is present
- `TELEGRAM_SEND_APPROVED=true`
- `TELEGRAM_SEND_APPROVAL_PHRASE` matches `TELEGRAM_SEND_APPROVAL_REQUIRED_PHRASE`
- Production readiness is `READY` when `TELEGRAM_SEND_REQUIRE_PRODUCTION_READY=true`

Run validation:

```bash
python -m pytest -q
python run_step167_telegram_approval_validation.py
python run_step167_production_cutover_check.py
```

Step167 still keeps live trading disabled. It only controls Telegram delivery and production cutover approval.

## Step168 — v4 Venue Schema + Source Policy Foundation

Step168 adds the v4 venue-aware foundation while preserving the existing Step167 ops safety base.

New execution venue scope:

```text
extended
hyperliquid
standx
```

New validation runner:

```bash
python run_step168_venue_foundation_validation.py
```

Expected output:

```text
STEP168_VENUE_FOUNDATION_VALIDATION_OK
live_source_policy_passed: True
```

Source policy rule:

```text
Price CSV, TradingView CSV, sample, fallback, synthetic/mock data, and optional research collectors cannot create live OrderIntent.
```

Live OrderIntent can only come from an approved venue execution source:

```text
extended_live
hyperliquid_live
standx_live
```

and only when venue health, data freshness, reconciliation, and kill switch checks are clean.

## Step169 — ResearchSignal v2 Venue Extension

Step169 extends ResearchSignal v2 with venue-aware execution context required by the v4 flow.

New fields added to ResearchSignal and `trade_permission`:

- `preferred_venue`
- `backup_venue`
- `venue_rank`
- `venue_health_score`
- `exchange_execution_score`
- `venue_block_reasons`
- `venue_execution_allowed`

Run validation:

```bash
python -m pytest -q
python run_step169_research_signal_venue_validation.py
```

Expected output:

```text
STEP169_RESEARCH_SIGNAL_VENUE_VALIDATION_OK
preferred_venue: hyperliquid
backup_venue: extended
```

Step169 still does not place orders. It only prepares venue-aware ResearchSignal data for Step170 Production Entry Gate.

## Step170 — v4 Production Entry Gate

Step170 upgrades the Step163 ResearchSignal permission gate into the full v4 Production Entry Gate. It still does not send orders. It only decides whether a validated Entry Candidate can become a normalized `OrderIntent` for future paper/shadow/live adapters.

Gate sequence:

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

New module:

```text
src/crypto_ai_system/trading/production_entry_gate.py
```

New runner:

```bash
python run_step170_production_entry_gate_validation.py
```

Expected output:

```text
STEP170_PRODUCTION_ENTRY_GATE_VALIDATION_OK
selected_venue: hyperliquid
order_intent_allowed: True
```

Important v4 safety rule:

```text
Price CSV, sample, fallback, mock, synthetic, and optional research collector data cannot create an OrderIntent.
```

The gate can create only a `CREATED` OrderIntent. It does not call any venue adapter and does not place live orders.

## Step171 — Execution Adapter Base + Paper Multi-Venue

Step171 adds the first v4 execution adapter layer for the three approved venues:

- Extended
- Hyperliquid
- StandX

This step is **paper-only**. It does not send live orders.

New modules:

```text
src/crypto_ai_system/execution/exchange_adapter_base.py
src/crypto_ai_system/execution/extended_adapter.py
src/crypto_ai_system/execution/hyperliquid_adapter.py
src/crypto_ai_system/execution/standx_adapter.py
src/crypto_ai_system/execution/venue_router.py
```

Validation:

```bash
python -m pytest -q
python run_step171_paper_multi_venue_validation.py
```

Expected output:

```text
STEP171_PAPER_MULTI_VENUE_VALIDATION_OK
selected_venue: hyperliquid
paper_status: PAPER_FILLED
live_order_executed: False
```

Safety rule:

```text
Step171 adapters only simulate paper orders. live_order_executed must remain false.
```


## Step172 v5 — Hot/Cold Path Foundation

Run validation:

```bash
python run_step172_v5_hot_cold_path_validation.py
python -m pytest -q
```

The Hot Path now evaluates entry candidates, creates an OrderIntent through the compatibility `ProductionEntryGate`, routes paper orders through the Step171 `VenueRouter`, and publishes events to a local JSONL EventBus. Store writes are handled by the Cold Path `StoreWriterWorker`. Live execution remains blocked.

## Step173 v5 — Parallel Gate Runner

Run validation:

```bash
python -m pytest -q
python run_step173_v5_parallel_gate_validation.py
```

The Hot Path now evaluates these independent gates concurrently:

- DataQualityGate
- LiquidityGate
- ResearchSignalGate
- VenueControlGate
- VenueHealthGate

Timeouts and exceptions fail closed. The service still publishes decisions to EventBus and does not perform direct DB/Telegram/Spreadsheet writes inside the Hot Path.

## Step174 v5 — Shadow Execution + Order Lifecycle

Step174 adds shadow execution and order lifecycle validation.

```text
OrderIntent
→ ShadowExecutionEngine
→ ShadowExchangeAdapter
→ ACK_SIMULATED
→ FILLED simulation
→ VenueReconciliation
→ RECONCILED
```

Run:

```bash
python run_step174_v5_shadow_execution_validation.py
```

Expected:

```text
STEP174_V5_SHADOW_EXECUTION_VALIDATION_OK
live_order_executed: False
```

Step174 does not send live orders. It only creates shadow payloads, simulates ACKs, validates lifecycle transitions, and publishes lifecycle events to the EventBus.

## Step175 — v5 StandX AuthDaemon

Step175 separates StandX JWT refresh from the adapter path. `StandXAdapter` and shadow adapter logic read token cache status only and fail closed when StandX auth is required but no usable token exists.

Run validation:

```bash
python run_step175_v5_standx_auth_validation.py
python -m pytest -q
```

Expected:

```text
STEP175_STANDX_AUTH_VALIDATION_OK
104 passed
```


## Step176 v5 — Live Learning Stores

Step176 adds the Cold Path evidence layer for Live Learning:

- Market Snapshot Store
- Signal Store
- Decision Store
- Execution Store
- Outcome Store
- Missed Trade Store

Hot Path still does not write directly to stores or reports. It only publishes events to EventBus. StoreWriterWorker consumes events and writes normalized JSONL records.

Run validation:

```bash
python run_step176_v5_live_learning_stores_validation.py
```


## Step177 v5 — Strategy Feedback Engine + Promotion Gate v2

Step177 adds the v5 feedback layer on top of Live Learning Stores. It reads Signal / Decision / Execution / Outcome / Missed Trade stores, generates labels, evaluates strategy performance, creates strategy update candidates, and runs Promotion Gate v2.

Key files:
- `src/crypto_ai_system/feedback/label_generator.py`
- `src/crypto_ai_system/feedback/strategy_feedback_engine.py`
- `src/crypto_ai_system/feedback/shadow_strategy_evaluator.py`
- `src/crypto_ai_system/feedback/strategy_version_registry.py`
- `src/crypto_ai_system/feedback/strategy_promotion_gate.py`
- `src/crypto_ai_system/feedback/feedback_report_renderer.py`
- `src/crypto_ai_system/feedback/telegram_feedback_reporter.py`
- `run_step177_v5_strategy_feedback_validation.py`

Safety rule: strategy candidates are never auto-applied to live. Only `approved_live` versions can create live OrderIntent in future stages, and promotion decisions remain operator-controlled.

## Step178 v5 Production Operation Re-alignment

Step178 reconnects the earlier Step167 ops safety layer to the v5 architecture.

New validation command:

```bash
python run_step178_v5_production_operation_validation.py
```

Main outputs:

- `storage/latest/v5_production_readiness_result.json`
- `storage/latest/v5_production_cutover_checklist.json`
- `STEP178_V5_BUILD_VALIDATION.json`

Safety boundary:

- live trading remains disabled
- live adapters remain disabled
- strategy promotion does not auto-apply to live
- Telegram send approval remains a separate manual gate


## Step179 — v5 Full Daily Operation Runner

Run the complete v5 daily shadow operation flow:

```bash
python run_step179_v5_daily_operation.py
```

The runner validates Hot/Cold Path handoff, shadow execution lifecycle, Cold Path store writing, strategy feedback generation, v5 production readiness, and Telegram feedback dry-run. It does not send live orders.

## Step180 — v5 Daily Report + Telegram Dry-Run Summary

Run the full v5 daily operation and build the operator-facing report/Telegram dry-run summary:

```bash
python run_step180_v5_daily_report_telegram_validation.py
```

Expected result:

```text
STEP180_V5_DAILY_REPORT_TELEGRAM_OK
```

Generated files:

- `data/reports/v5_daily_operation_report.md`
- `data/telegram/v5_daily_operation_telegram_dry_run.json`
- `storage/latest/v5_daily_operation_summary.json`
- `storage/latest/v5_daily_operation_report_result.json`

Step180 remains dry-run/shadow-only. It does not execute live orders, send real Telegram messages, or auto-apply strategy updates.

## Step181 — v5 Operator Command Layer

Step181 adds a safe operator command layer for Telegram/Web read-only panels.

Supported commands:

- `/health`
- `/position`
- `/orders`
- `/feedback`
- `/kill`
- `/reduce`
- `/close`

Safety policy:

- `/health`, `/position`, `/orders`, and `/feedback` are read-only.
- `/reduce` and `/close` are accepted only as dry-run/audit commands in this step.
- `/kill` writes only a local kill-switch flag when explicitly called with `write_allowed=true`.
- No live order is executed in Step181.

Validation:

```bash
python run_step181_v5_operator_command_validation.py
```

## Step182 v5 — Telegram Command Routing + Web Read-Only Panel

Step182 connects the Step181 operator command handler to a safe Telegram dry-run command router and a framework-free Web read-only panel payload builder.

Validation:

```bash
python run_step182_v5_telegram_web_command_validation.py
```

Safety boundary:

- Telegram real send remains disabled.
- Web panel is read-only.
- `/reduce` and `/close` are dry-run/audit only.
- `/kill` only writes a local kill-switch flag when explicitly allowed.
- No live adapter call or live order execution occurs.

## Step183 v5 — Operator Access Control + Command Audit

Adds operator allowlist, role-based command permissions, emergency confirmation phrase checks, and append-only command audit logging.

Validation:

```bash
python run_step183_v5_operator_access_control_validation.py
python -m pytest -q
```

Safety: no live adapter call, no real Telegram send, `/reduce` and `/close` remain dry-run only.


## Step184 v5 — Incident Runbook + Recovery Command Layer

Adds `/incident`, `/recover`, `/resume`, `/disable-venue`, and `/enable-venue` on top of the Step183 access-control layer. Recovery actions are plan/local-flag only; no live adapter call or live order execution occurs.

Validation:

```bash
python run_step184_v5_incident_recovery_validation.py
python -m pytest -q
```

## Step185 v5 — Venue Control Gate Integration

Run validation:

```bash
python run_step185_v5_venue_control_gate_validation.py
```

Expected:

```text
STEP185_VENUE_CONTROL_GATE_VALIDATION_OK
router_selected_venue: extended
hot_path_status: HOT_PATH_BLOCKED_BY_PARALLEL_GATE
live_order_executed: False
```

Step185 connects local `/disable-venue` flags to VenueControlGate, VenueHealthGate, VenueRouter, and HotPathOrderService. Disabled venues are removed from routing eligibility. Live execution remains disabled.

## Step186 — v5 Venue Control Status Report Integration

Step186 connects local venue-control flags to daily operation reporting surfaces.

New outputs:
- `storage/latest/v5_venue_control_status_report.json`
- Venue Control section in `data/reports/v5_daily_operation_report.md`
- Venue Control section in `data/telegram/v5_daily_operation_telegram_dry_run.json`
- `/api/venue-control` read-only Web Panel route

Validation:

```bash
python run_step186_v5_venue_control_status_report_validation.py
python -m pytest -q
```

Safety boundary remains unchanged: no live order execution, no real adapter calls, local venue-control flags only.


## Step187 — v5 Venue Control Incident Automation

Run validation:

```bash
python run_step187_v5_venue_control_incident_validation.py
```

Expected result:

```text
STEP187_VENUE_CONTROL_INCIDENT_AUTOMATION_OK
```

Step187 links local venue-control state to incident severity and recovery-plan generation. It remains read-only and does not execute recovery or live trading actions.

## Step188 — v5 Safety Boundary Regression Suite

Step188 adds a local regression suite that verifies critical v5 safety boundaries remain intact:

- live execution blocked
- live adapter calls blocked
- auto recovery blocked
- auto strategy promotion blocked
- Telegram real send blocked
- Web mutating commands blocked
- Price CSV / sample / fallback / optional research collectors blocked as live order sources
- disabled venue routing blocked

Run:

```bash
python run_step188_v5_safety_boundary_regression.py
```

Expected:

```text
STEP188_SAFETY_BOUNDARY_REGRESSION_OK
```

## Step189 — v5 Package Audit + Test Inventory Cleanup

Step189 adds a preserve-first package audit layer. It does not remove functional modules, compatibility wrappers, tests, docs, runner scripts, or sample fixtures. It inventories package contents, test coverage files, validation artifacts, runtime artifact candidates, and safe cleanup targets.

Run:

```bash
python run_step189_v5_package_audit_cleanup.py
```

Output:

- `STEP189_V5_PACKAGE_AUDIT_CLEANUP_REPORT.md`
- `STEP189_V5_BUILD_VALIDATION.json`
- `storage/latest/step189_package_audit_result.json`
- `data/reports/step189_package_inventory.json`
- `data/reports/step189_test_inventory.json`

Cleanup policy is intentionally conservative: only cache/compiled artifacts such as `__pycache__`, `.pytest_cache`, `*.pyc`, and `.DS_Store` are safe automatic cleanup candidates.

## Step190 v5 Release Package Profile

Generate developer/release/audit package manifests and runtime artifact pruning manifests:

```bash
python run_step190_v5_release_package_profile.py
```

Outputs:

- `storage/latest/step190_release_package_profile_result.json`
- `data/reports/step190_package_profiles.json`
- `data/reports/step190_runtime_pruning_manifest.json`
- `STEP190_V5_RELEASE_PACKAGE_PROFILE_REPORT.md`

Step190 is dry-run only. It does not delete functional modules, tests, reports, or runtime artifacts from the source package.


## Step191 v5 — Actual Release Package Builder

Step191 creates an actual release ZIP from the Step190 release profile manifest.

Run:

```bash
python run_step191_v5_actual_release_package_builder.py
```

Outputs:

```text
dist/crypto_ai_system_v5_release_package.zip
dist/release_package_manifest.json
storage/latest/step191_release_package_builder_result.json
STEP191_V5_ACTUAL_RELEASE_PACKAGE_BUILDER_REPORT.md
```

Safety boundary:

- Source package is not destructively modified.
- Tests, step reports, validation JSON, and runtime outputs are excluded only from the release ZIP.
- Developer package remains preserved.
- No live order, adapter call, Telegram real send, or auto-live strategy apply is performed.

### Step192 v5 Release Smoke Install Validation

Run:

```bash
python run_step192_v5_release_smoke_install_validation.py
```

This validates the generated release ZIP as a standalone extracted package and runs dry-run smoke checks without live execution.


## Step193 v5 Runtime Config Validation + Env Template Hardening

Step193 hardens release runtime configuration before any production cutover. It validates `.env.example`, `config/settings.yaml`, operator allowlist policy, and release ZIP runtime files. The validator enforces live-disabled defaults, Telegram dry-run defaults, Hot Path live execution disabled, recovery auto-execution disabled, StandX adapter refresh disabled, research-source live-order blocking, and operator allowlist fail-closed behavior.

Run:

```bash
python run_step193_v5_runtime_config_validation.py
```

Expected result:

```text
STEP193_V5_RUNTIME_CONFIG_VALIDATION_OK
env_template_safe: True
settings_yaml_safe: True
operator_allowlist_safe: True
release_profile_safe: True
dangerous_override_count: 0
```

Safety boundary remains unchanged: no live orders, no real adapter calls, no Telegram real send, no auto-live strategy apply, and no destructive pruning.

## Step194 v5 Secrets Handling + Local Override Policy

Step194 adds a secrets and local override policy layer before any production cutover. It validates that real `.env`, local override files, operator allowlists, venue credentials, Telegram tokens, StandX tokens, and exchange credentials remain local-only and are excluded from release packages.

Run:

```bash
python run_step194_v5_secrets_policy_validation.py
```

Expected result:

```text
STEP194_V5_SECRETS_POLICY_VALIDATION_OK
gitignore_safe: True
env_example_safe: True
local_override_policy_safe: True
release_zip_safe: True
leaked_secret_count: 0
```

Local-only files are intentionally excluded from Git/release ZIP:

```text
.env
.env.local
.env.production
config/local_overrides.yaml
config/operator_allowlist.json
config/venue_credentials.json
config/secrets.yaml
secrets/venue_credentials.json
secrets/telegram_bot_token.txt
secrets/standx_auth_token.json
```

Only templates/examples may remain in the developer package, such as `.env.example`, `config/local_overrides.example.yaml`, and `config/operator_allowlist.example.json`. The release package excludes `secrets/` entirely.

Safety boundary remains unchanged: no live orders, no real adapter calls, no Telegram real send, no auto-live strategy apply, and no destructive cleanup.

## Step195 v5 Production Cutover Preflight Checklist

Step195 adds a fail-closed production cutover preflight layer. It does not enable live trading. Instead, it composes the previous release, runtime config, secrets, release smoke, and safety regression checks into one operator-facing checklist.

Main entry point:

```bash
python run_step195_v5_production_cutover_preflight.py
```

Expected dry-run result:

```text
STEP195_V5_PRODUCTION_CUTOVER_PREFLIGHT_OK
preflight_status: STEP195_PRODUCTION_CUTOVER_PREFLIGHT_DRY_RUN_OK
cutover_allowed: False
passed_checks: 8/8
blocking_failure_count: 0
```

The dry-run mode can confirm readiness but cannot approve production cutover. Production mode remains fail-closed unless local-only production inputs, human acknowledgement, and the exact confirmation phrase are provided.

Preflight checklist categories:

- release package build
- runtime config safe defaults
- secrets/local override exclusion
- release package standalone smoke test
- safety boundary regression
- local production inputs
- manual production acknowledgement
- production confirmation phrase

Safety guarantees remain unchanged:

- `live_order_executed = False`
- `real_adapter_call_performed = False`
- `telegram_real_send = False`
- `auto_live_apply = False`
- `auto_recovery_execute = False`

## Step196 v5 Production Cutover Simulation Mode

Step196 adds a simulation-only production cutover path. It creates temporary local-only placeholder inputs, runs the Step195 production preflight in `production` mode, verifies that the preflight can reach the approval boundary, and then intentionally does **not** apply cutover.

Run:

```bash
python run_step196_v5_production_cutover_simulation.py
```

Expected safe result:

```text
STEP196_V5_PRODUCTION_CUTOVER_SIMULATION_OK
preflight_status: STEP195_PRODUCTION_CUTOVER_PREFLIGHT_READY
preflight_cutover_allowed: True
actual_cutover_executed: False
actual_live_mode_enabled: False
live_order_executed: False
telegram_real_send: False
```

## Step197 v5 Production Cutover Lockbox + Manual Approval Artifact

Step197 adds a lockbox-style manual approval artifact for the production cutover path. It binds the operator identity, acknowledgement statement, confirmation phrase hash, release package SHA256, and production preflight result SHA256 into a tamper-evident JSON artifact.

Run:

```bash
python run_step197_v5_production_cutover_lockbox.py
```

Expected safe result:

```text
STEP197_V5_PRODUCTION_CUTOVER_LOCKBOX_OK
preflight_status: STEP195_PRODUCTION_CUTOVER_PREFLIGHT_READY
preflight_cutover_allowed: True
artifact_hash_valid: True
actual_cutover_executed: False
actual_live_mode_enabled: False
live_order_executed: False
telegram_real_send: False
```

Generated artifacts:

```text
storage/latest/production_cutover_lockbox_latest.json
data/events/production_cutover_lockbox_audit.jsonl
data/reports/production_cutover_lockbox_<approval_id>.json
STEP197_V5_PRODUCTION_CUTOVER_LOCKBOX_REPORT.md
STEP197_V5_BUILD_VALIDATION.json
```

The lockbox does not store the raw cutover confirmation phrase. It stores only `confirmation_phrase_sha256` and a boolean match result. It also does not apply production cutover, enable live mode, call venue adapters, send Telegram messages, or execute orders.

## Step198 v5 - Production Cutover Final Gate

Step198 adds a final production cutover gate that consumes the Step197 lockbox artifact and marks the system as `STEP198_PRODUCTION_CUTOVER_FINAL_GATE_READY` only when the lockbox is valid, preflight was ready, the operator evidence is present, and all safety flags remain non-live.

This is still a ready-state artifact only. It does not enable live mode, does not call venue adapters, does not execute orders, and does not send Telegram messages.

Run:

```bash
python run_step198_v5_production_cutover_final_gate.py
```

Expected status:

```text
STEP198_V5_PRODUCTION_CUTOVER_FINAL_GATE_OK
final_gate_ready: True
cutover_execution_allowed: False
live_mode_enable_allowed: False
actual_cutover_executed: False
actual_live_mode_enabled: False
```

## Step199 v5 Production Cutover Operator Checklist Export

Step199 adds a human-review checklist exporter for the production cutover evidence chain.
It aggregates the Step197 lockbox artifact, Step198 final gate result, release package hash,
preflight hash, runtime config validation, and secrets policy validation into JSON and Markdown
operator-review artifacts.

Generated artifacts:

- `storage/latest/production_cutover_operator_checklist_latest.json`
- `data/reports/production_cutover_operator_checklist.md`
- `data/events/production_cutover_operator_checklist_audit.jsonl`

Safety boundary remains unchanged:

- `production_cutover_executable = False`
- `live_mode_enable_allowed = False`
- `actual_cutover_executed = False`
- `actual_live_mode_enabled = False`
- `live_order_executed = False`
- `real_adapter_call_performed = False`
- `telegram_real_send = False`

Run validation:

```bash
python run_step199_v5_production_cutover_operator_checklist.py
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q tests/test_step199_v5_production_cutover_operator_checklist.py
```

## Step200 — v5 Milestone 200 System Snapshot + End-to-End Audit Report

Step200 adds a milestone snapshot and end-to-end audit artifact for the v5 system. It aggregates package inventory, test/runner inventory, required v5 step reports, release ZIP status, runtime config validation, secrets policy validation, lockbox/final-gate/checklist validation, and final no-live safety boundary status.

Run:

```bash
python run_step200_v5_milestone_snapshot_audit.py
```

Expected dry-run result:

```text
STEP200_V5_MILESTONE_SNAPSHOT_AUDIT_OK
readiness_status: MILESTONE_200_REVIEW_READY_NO_LIVE_EXECUTION
production_cutover_executable: False
live_mode_enable_allowed: False
actual_cutover_executed: False
actual_live_mode_enabled: False
live_order_executed: False
telegram_real_send: False
```

Generated artifacts:

```text
storage/latest/step200_v5_milestone_snapshot_audit_latest.json
data/reports/step200_v5_milestone_snapshot_audit_report.md
STEP200_V5_MILESTONE_SNAPSHOT_AUDIT_REPORT.md
STEP200_V5_BUILD_VALIDATION.json
```

Step200 is audit-only. It does not enable live trading, call adapters, place orders, send Telegram messages, auto-run recovery, auto-promote strategies, or delete functional code.

## Step201 v5 Roadmap Gap + Strategy Backtest Revalidation

Run:

```bash
python run_step201_v5_gap_strategy_revalidation.py
```

Outputs:

- `STEP201_V5_GAP_STRATEGY_REVALIDATION_REPORT.md`
- `STEP201_V5_ROADMAP_GAP_STRATEGY_REVALIDATION_REPORT.md`
- `STEP201_V5_STRATEGY_BACKTEST_REVALIDATION_PLAN.md`
- `STEP201_V5_BUILD_VALIDATION.json`
- `storage/latest/step201_v5_roadmap_gap_report_latest.json`
- `storage/latest/step201_strategy_backtest_revalidation_plan_latest.json`
- `data/reports/step201_v5_roadmap_gap_report.md`
- `data/reports/step201_strategy_backtest_revalidation_plan.md`

Step201 is non-executing. It does not run live trading, call live adapters, execute actual backtests, send Telegram, or enable production cutover.

## Step202 v5 Real API Response Validation Layer

Step202 adds a captured-response/manual-fixture validation layer for real API schema readiness before any source can influence live-cutover decisions.

Validated source groups:

- Price CSV directory, hard-required system input
- Binance Futures public derivatives responses
- DefiLlama stablecoin liquidity responses
- Coin Metrics exchange-flow response aliases
- Farside BTC ETF manual CSV format
- Hyperliquid public/read-only venue response
- StandX readiness placeholder
- Extended readiness placeholder

Run:

```bash
python run_step202_v5_real_api_response_validation.py
```

Safety boundary:

- No external API call is performed by the validation runner.
- Optional API failures/missing samples default to neutral status.
- Price data remains the only hard-required input.
- Live order execution, real adapter calls, Telegram real send, auto recovery, and auto live apply remain disabled.

## Step203 v5 Strategy Backtest Matrix Execution

Step203 executes the Step201 strategy matrix on local BTC price CSV data and compares `price_structure_only` against `research_signal_v2_permission_gate` across 15m/1h/4h, RR 2.0/2.5/3.0/4.0, and LONG/SHORT. It creates metrics CSV/JSON and comparison reports under `data/reports/` and `storage/latest/`. This is local backtest execution only: no external API call, no live adapter call, no live order execution, and no production cutover permission.

## Step204 v5 Backtest Result Ranking

Run:

```bash
PYTHONPATH=src python run_step204_v5_backtest_result_ranking.py
```

This ranks Step203 backtest comparison groups, creates promotion blocker classifications, and writes CSV/JSON/Markdown review outputs. It does not promote strategies automatically and does not perform live execution.

## Step205 v5 Walk-Forward Validation

Step205 adds in-sample/out-of-sample walk-forward validation for the Step204 ranked strategy candidates. It produces review-only candidate status and does not auto-promote any strategy or enable live execution.

Runner:

```bash
python run_step205_v5_walk_forward_validation.py
```


## Step206 v5 Candidate Parameter Sensitivity Test

Step206 adds parameter sensitivity checks for top Step205 candidates across RR offsets and split ratios. It performs local backtest-only validation, does not auto-promote strategies, and does not call external APIs or live adapters.


## Step207 v5 Expanded OOS Validation

Step207 validates strategy candidates across expanded out-of-sample windows and simple market-regime buckets. It produces review/watchlist/blocked classifications while keeping auto promotion and live execution disabled.

## Step208 v5 Paper Trading Candidate Registry
Step208 registers Step207 expanded OOS review-only candidates into a paper-trading candidate registry. It enables observation metadata only and does not execute paper orders, promote strategies automatically, or enable live trading.

Run:
```bash
PYTHONPATH=src python run_step208_v5_paper_trading_candidate_registry.py
```

## Step209 v5 Paper Observation Queue
Step209 converts Step208 paper-trading registry candidates into a track-only paper observation queue. It enables signal observation metadata only and still blocks paper order execution, live adapter calls, Telegram real sends, auto strategy promotion, and live trading.

Generated artifacts:

- `storage/latest/step209_paper_observation_queue_latest.json`
- `data/reports/step209_paper_observation_queue.json`
- `data/reports/step209_paper_observation_queue.csv`
- `data/reports/step209_paper_observation_queue_report.md`

Run:
```bash
PYTHONPATH=src python run_step209_v5_paper_observation_queue.py


## Step210 v5 Paper Signal Replay

Step210 consumes the Step209 paper observation queue and replays eligible observation candidates on local BTC price CSV data.

It produces replay evidence only:

- `data/reports/step210_paper_signal_replay_events.json`
- `data/reports/step210_paper_signal_replay_summary.json`
- `data/reports/step210_paper_signal_replay_summary.csv`
- `data/reports/step210_paper_signal_replay_report.md`
- `storage/latest/step210_paper_signal_replay_latest.json`

Safety boundary:

- no paper order execution
- no live order execution
- no real adapter calls
- no Telegram real send
- no external API calls
- no automatic strategy promotion
- no production cutover

Run:

```bash
PYTHONPATH=src python run_step210_v5_paper_signal_replay.py
PYTHONPATH=src python -m pytest -q tests/test_step210_v5_paper_signal_replay.py
```

PowerShell:

```powershell
$env:PYTHONPATH="src"
python run_step210_v5_paper_signal_replay.py
python -m pytest -q tests/test_step210_v5_paper_signal_replay.py
```


## Step211 v5 Paper Execution Dry-Run Bridge

Step211 consumes Step210 paper signal replay evidence and creates dry-run Paper OrderIntent artifacts.

It validates order-intent schema, idempotency keys, and candidate-level dry-run summaries without submitting any paper order or calling any adapter.

Generated outputs:

- `data/reports/step211_paper_execution_dry_run_intents.json`
- `data/reports/step211_paper_execution_dry_run_summary.json`
- `data/reports/step211_paper_execution_dry_run_summary.csv`
- `data/reports/step211_paper_execution_dry_run_report.md`
- `storage/latest/step211_paper_execution_dry_run_bridge_latest.json`

Safety boundary:

- no paper order submission
- no adapter routing
- no shadow execution
- no order lifecycle simulation
- no live order execution
- no real adapter calls
- no Telegram real send
- no external API calls
- no automatic strategy promotion
- no production cutover

Run:

```bash
PYTHONPATH=src python run_step211_v5_paper_execution_dry_run_bridge.py
PYTHONPATH=src python -m pytest -q tests/test_step211_v5_paper_execution_dry_run_bridge.py
```

PowerShell:

```powershell
$env:PYTHONPATH="src"
python run_step211_v5_paper_execution_dry_run_bridge.py
python -m pytest -q tests/test_step211_v5_paper_execution_dry_run_bridge.py
```


## Step212 v5 Simulated Paper Order Lifecycle

Step212 consumes Step211 dry-run Paper OrderIntent artifacts and creates local simulated lifecycle events.

Lifecycle sequence:

```text
SIMULATED_SUBMIT
??SIMULATED_ACK
??SIMULATED_FILL
??SIMULATED_CLOSE
```

Generated outputs:

- `data/reports/step212_simulated_paper_order_lifecycle_events.json`
- `data/events/step212_simulated_paper_order_lifecycle_events.jsonl`
- `data/reports/step212_simulated_paper_order_lifecycle_summary.json`
- `data/reports/step212_simulated_paper_order_lifecycle_summary.csv`
- `data/reports/step212_simulated_paper_order_lifecycle_report.md`
- `storage/latest/step212_simulated_paper_order_lifecycle_latest.json`

Safety boundary:

- local lifecycle simulation only
- no paper order submission
- no adapter routing
- no ShadowExecutionEngine call
- no live order execution
- no real adapter calls
- no Telegram real send
- no external API calls
- no automatic strategy promotion
- no production cutover

Run:

```bash
PYTHONPATH=src python run_step212_v5_simulated_paper_order_lifecycle.py
PYTHONPATH=src python -m pytest -q tests/test_step212_v5_simulated_paper_order_lifecycle.py
```

PowerShell:

```powershell
$env:PYTHONPATH="src"
python run_step212_v5_simulated_paper_order_lifecycle.py
python -m pytest -q tests/test_step212_v5_simulated_paper_order_lifecycle.py
```


## Step213 v5 Paper Lifecycle Outcome Store

Step213 consumes Step212 simulated paper order lifecycle summaries and normalizes them into paper lifecycle outcome evidence records.

Generated outputs:

- `data/reports/step213_paper_lifecycle_outcome_records.json`
- `data/stores/step213_paper_lifecycle_outcomes.jsonl`
- `data/reports/step213_paper_lifecycle_outcome_candidate_aggregates.json`
- `data/reports/step213_paper_lifecycle_outcome_candidate_aggregates.csv`
- `data/reports/step213_paper_lifecycle_outcome_store_report.md`
- `storage/latest/step213_paper_lifecycle_outcome_store_latest.json`

Purpose:

- create feedback-engine-readable paper outcome evidence
- aggregate outcomes by paper observation candidate
- classify candidates as review-only / watchlist / blocked
- keep strategy promotion disabled

Safety boundary:

- no paper order execution
- no adapter routing
- no ShadowExecutionEngine call
- no live order execution
- no real adapter calls
- no Telegram real send
- no external API calls
- no automatic strategy promotion
- no production cutover

Run:

```bash
PYTHONPATH=src python run_step213_v5_paper_lifecycle_outcome_store.py
PYTHONPATH=src python -m pytest -q tests/test_step213_v5_paper_lifecycle_outcome_store.py
```

PowerShell:

```powershell
$env:PYTHONPATH="src"
python run_step213_v5_paper_lifecycle_outcome_store.py
python -m pytest -q tests/test_step213_v5_paper_lifecycle_outcome_store.py
```
