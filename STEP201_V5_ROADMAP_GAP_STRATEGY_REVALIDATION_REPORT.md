# Step201 v5 Roadmap Closure + Remaining Live-Cutover Gap Report

## Status
- Status: `STEP201_V5_ROADMAP_GAP_REPORT_OK`
- Scope: `priority_1_gap_report_and_priority_3_strategy_backtest_revalidation`
- Milestone reference: `MILESTONE_200_REVIEW_READY_NO_LIVE_EXECUTION`
- Total gap items: 6
- Live-cutover blockers: 6
- Strategy-validation blockers: 4

## Priority focus
- Priority 1: Remaining live-cutover gap report
- Priority 3: Strategy backtest / ResearchSignal permission-gate revalidation

## Remaining gaps
### GAP-P1-001 — Separate remaining live-cutover blockers from completed v5 dry-run architecture
- Priority: 1
- Area: `live_cutover_gap_report`
- Current state: Step200 confirms review-ready architecture but actual cutover and live mode remain blocked.
- Required next action: Maintain a canonical remaining-gap report that classifies blockers into API validation, strategy validation, operations, deployment, and live execution.
- Blocking live cutover: True
- Blocking strategy validation: False
- Acceptance criteria:
  - Every blocker has owner-ready acceptance criteria.
  - No item implies live trading can start before API, strategy, and paper validation are complete.
  - Report is generated as both JSON and Markdown.

### GAP-P1-002 — Validate live API schemas before any adapter can influence production decisions
- Priority: 1
- Area: `real_api_validation`
- Current state: Collectors/adapters exist structurally, but real response schema drift and rate-limit behavior remain unproven.
- Required next action: Run real-response validation for Binance Futures, DefiLlama, Coin Metrics, Farside CSV, Hyperliquid, StandX, and Extended.
- Blocking live cutover: True
- Blocking strategy validation: True
- Acceptance criteria:
  - Timestamp normalization validated for every source.
  - Missing optional fields default to neutral scoring.
  - External API failures never stop the whole system.
  - Price data remains the only hard-required source.

### GAP-P1-003 — Confirm operator identity, secrets, venue credentials, and Telegram routing in local-only production environment
- Priority: 1
- Area: `operator_live_readiness`
- Current state: Secrets policy, lockbox, and final gate exist, but real local-only credentials have not been validated in a production host.
- Required next action: Run local-only production readiness with real secrets outside release ZIP and verify no secret leakage.
- Blocking live cutover: True
- Blocking strategy validation: False
- Acceptance criteria:
  - Release ZIP contains no secrets or operator allowlist.
  - Local-only credentials are loaded only from explicitly approved paths.
  - Operator allowlist and emergency phrases are validated without storing raw secrets.

### GAP-P3-001 — Rebuild strategy validation around RR, timeframe, direction, and permission-gate comparisons
- Priority: 3
- Area: `strategy_backtest_revalidation`
- Current state: Backtest engine and parameter sweep exist, but the v5 ResearchSignal/permission gate effect needs a focused matrix.
- Required next action: Generate a canonical strategy validation matrix for RR 2.0/2.5/3.0/4.0 across 15m/1h/4h and permission-gate modes.
- Blocking live cutover: True
- Blocking strategy validation: True
- Acceptance criteria:
  - Compare baseline price-structure-only vs ResearchSignal permission-gated mode.
  - Report win rate, expectancy R, profit factor, max drawdown, trade frequency, MFE, MAE, and side/regime performance.
  - Flag configurations with too few trades as statistically weak.

### GAP-P3-002 — Run long-duration paper trading after backtest candidates are selected
- Priority: 3
- Area: `paper_trading_validation`
- Current state: Paper/shadow components exist, but a 2-4 week live-market paper run has not been completed.
- Required next action: Select candidate configurations from the backtest matrix and run paper trading with full event/audit capture.
- Blocking live cutover: True
- Blocking strategy validation: True
- Acceptance criteria:
  - At least 2 weeks of paper signals captured.
  - Every signal has hypothetical entry, SL, TP, permission decision, and outcome.
  - Operator kill/recover/venue disable commands are rehearsed without live mutation.

### GAP-P3-003 — Calibrate ResearchSignal weights against historical BTC outcomes
- Priority: 3
- Area: `research_signal_weight_calibration`
- Current state: ResearchSignal v2 score categories exist, but weights and thresholds are not yet proven by market regime.
- Required next action: Measure score bucket forward returns and permission-gate contribution by trend/range/high-volatility regimes.
- Blocking live cutover: True
- Blocking strategy validation: True
- Acceptance criteria:
  - ResearchSignal improves drawdown or expectancy versus baseline.
  - Risk-level thresholds are documented and regression tested.
  - Neutral/missing optional data remains neutral and does not produce hidden bias.

## Recommended next steps
- Step201: generate canonical live-cutover gap report and strategy validation matrix.
- Step202: validate real API schemas and failure behavior before live-source usage.
- Step203: execute backtest matrix and compare permission-gate ON/OFF performance.
- Step204: select paper-trading candidates only after backtest evidence is acceptable.

## Safety boundary
- production_cutover_executable: False
- live_mode_enable_allowed: False
- actual_cutover_executed: False
- actual_live_mode_enabled: False
- live_order_executed: False
- real_adapter_call_performed: False
- telegram_real_send: False
