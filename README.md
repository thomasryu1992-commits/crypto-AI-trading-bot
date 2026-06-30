# Crypto AI System — Step286 Registry / Source QA / Data Snapshot Hardening

This package is a guarded crypto research, paper-trading review, and signed-testnet-preparation system. The current source handoff includes **Step282 canonical status sync/runtime artifact hygiene**, **Step283 canonical registry layer**, **Step284 Source QA agent**, **Step285 Data Snapshot Registry hardening**, and the prior **Step286 ResearchSignal feature lineage fix** on top of the Step258~Step281 review-only chain.

The system is still **not live-trading ready**. Live execution, signed testnet execution, external order submission, API key value access, secret file access/creation, score-weight auto-application, settings mutation, real exchange routing, and automatic promotion remain disabled by design.

## Current Validation Wording

Use this wording for the current ZIP:

```text
Step286 source handoff: Step282 status sync + Step283~285 registry/source QA/data snapshot hardening + Step286 ResearchSignal lineage fix 검증 통과
```

Do **not** describe this package as production-validated, live-trading-validated, signed-testnet-execution-validated, or operating-validated.

## Current Package Status

```text
Current package: Step286 ResearchSignal lineage fix + Step283~285 registry/source QA/data snapshot hardening + Step282 canonical status sync/runtime artifact hygiene + Step281 explicit signed testnet execution approval packet
Project version: step286_researchsignal_feature_lineage_fix
Validated scope: source structure, review artifacts, disabled safety boundaries, append-only registry layer, Source QA fail-closed checks, Data Snapshot Registry hardening, ResearchSignal data/feature/source lineage, packaging hygiene, focused regression tests
Production/live trading validation: not performed
Live order execution: disabled
Signed testnet execution: disabled
Ready for signed testnet execution: false
Testnet order submission: disabled
External order submission: disabled
Place order: disabled
Cancel order: disabled
Signed order executor: disabled
API key value access: disabled
Secret file access/creation: disabled
Score-weight auto-apply: disabled
Settings score-weight mutation: disabled
Runtime settings mutation: disabled
Automatic promotion: disabled
Current allowed stage: review-only / shadow / paper-preparation
Paper possible: yes, subject to data-health and risk-gate checks
Signed testnet execution allowed: no
Live trading allowed: no
```


## Step283~285 Registry / Source QA / Data Snapshot Hardening

```text
Step283 adds append-only canonical registries under storage/registries/.
Step284 adds Source QA checks that fail closed on missing price, stale price, missing source bundle hash, fallback/synthetic/sample data, or incomplete source metadata.
Step285 hardens Data Snapshot manifests with hard_required_sources_present, optional_sources_missing, stale_source_count, fallback/synthetic/sample flags, data_quality_status, and Data Snapshot Registry records.

Registry files are evidence artifacts, not runtime config. Missing registries may be created, but damaged registries fail closed and must not be silently regenerated.
```

## Source Handoff / Validation Bundle Boundary

```text
Source handoff ZIP:
- includes source code, config templates, tests, docs, and review reports
- excludes runtime outputs under storage/, data/reports/, data/stores/, and dist/

Validation bundle ZIP:
- may include runtime evidence such as data/reports/, data/stores/, storage/latest/, storage/logs/, and docs/
- is separated from source handoff so generated artifacts cannot be mistaken for source state
```

## Current Focused Validation Commands

```bash
PYTHONPATH=src python -m compileall -q src config tests scripts
PYTHONPATH=src pytest -q tests/test_step282_*.py tests/test_step283_*.py tests/test_step284_*.py tests/test_step285_*.py tests/test_step286_*.py
PYTHONPATH=src pytest -q tests/test_step280_*.py tests/test_step281_*.py tests/test_step282_*.py tests/test_step283_*.py tests/test_step284_*.py tests/test_step285_*.py tests/test_step286_*.py
PYTHONPATH=src pytest -q tests/test_step258_*.py tests/test_step259_*.py tests/test_step260_*.py tests/test_step261_*.py tests/test_step262_*.py tests/test_step263_*.py tests/test_step264_*.py tests/test_step265_*.py tests/test_step266_*.py tests/test_step267_*.py tests/test_step268_*.py tests/test_step269_*.py tests/test_step270_*.py tests/test_step271_*.py tests/test_step272_*.py tests/test_step273_*.py tests/test_step274_*.py tests/test_step275_*.py tests/test_step276_*.py tests/test_step277_*.py tests/test_step278_*.py tests/test_step279_*.py tests/test_step280_*.py tests/test_step281_*.py tests/test_step282_*.py tests/test_step283_*.py tests/test_step284_*.py tests/test_step285_*.py tests/test_step286_*.py
```

## Known Next Blockers

```text
Step283~285 remain planned registry hardening steps.
Step286 fixes ResearchSignal feature lineage at signal creation time.
Later signed testnet execution remains blocked until a separate explicit unlock gate is implemented and approved.
```

## Core Architecture

```text
Data Collection
→ Feature Store
→ Research Engine
→ ResearchSignal v2
→ Trading Permission Gate
→ Paper/Review Artifacts
→ Feedback / Calibration Review
```

Step258~273 focuses on ResearchSignal v2 calibration, auditable shadow/paper feedback, raw data lineage, canonical order ID chaining, paper reconciliation evidence, and signed testnet contract preflight:

```text
Additional Feature Store data
→ ResearchSignal v2 score components
→ Permission gate
→ Weight calibration profiles
→ Manual approval packets
→ Disabled dry-run diff
→ Final manual approval record
→ Disabled settings-write preview/export
→ Auditable shadow/paper lineage hardening
→ Regression hardening and source artifact fail-closed cleanup
```

## Installation

### Source handoff setup

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install -r requirements-dev.txt
python -m pip install -e ".[dev]"
```

### Plain checkout import check

The root compatibility surface must import without `PYTHONPATH=src`:

```bash
env -u PYTHONPATH python -c "from execution.testnet_executor import TestnetExecutor"
```


## Step266 Operational Flow Repair

This handoff restores the historical limited-live readiness report import surface that was required by the operational runners.

Canonical implementation:

```text
src/crypto_ai_system/reports/limited_live_readiness.py
```

Legacy compatibility wrapper:

```text
reports/limited_live_readiness.py
```

Updated runner imports:

```text
run_full_cycle.py
run_step150_validation.py
run_limited_live_readiness_report.py
```

Operational smoke commands:

```bash
PYTHONPATH=src:. python run_full_cycle.py
PYTHONPATH=src:. python run_stable_pipeline.py
PYTHONPATH=src:. python run_operational_dry_run.py
```

Safety invariants remain hard-locked:

```text
live_trading_allowed = false
testnet_order_submission_allowed = false
real_telegram_send_allowed = false
external_order_submission_performed = false
```

## Main Validation Commands

Run focused latest validation:

```bash
python -m pytest -q tests/test_step266_researchsignal_profile_final_apply_approval_validator.py
python -m pytest -q tests/test_step266_operational_flow_repair.py
python -m pytest -q tests/test_step267_researchsignal_profile_disabled_settings_write_preview.py
```

Run the Step258~267 ResearchSignal review chain tests:

```bash
python -m pytest -q \
  tests/test_step258_feature_store_researchsignal_permission_gate.py \
  tests/test_step259_researchsignal_weight_calibration.py \
  tests/test_step260_researchsignal_profile_review_only_calibration.py \
  tests/test_step261_researchsignal_profile_manual_approval_packet.py \
  tests/test_step262_researchsignal_profile_approval_intake_validator.py \
  tests/test_step263_researchsignal_profile_review_only_staging_handoff.py \
  tests/test_step264_researchsignal_profile_pre_apply_review_validator.py \
  tests/test_step265_researchsignal_profile_disabled_apply_dry_run.py \
  tests/test_step266_researchsignal_profile_final_apply_approval_validator.py \
  tests/test_step267_researchsignal_profile_disabled_settings_write_preview.py
```

Run the Step266 report:

```bash
python scripts/report_step266_researchsignal_profile_final_apply_approval_validator.py
```

Run Step266 with an explicit Feature Store matrix and approval path:

```bash
python scripts/report_step266_researchsignal_profile_final_apply_approval_validator.py \
  --matrix storage/features/research_feature_matrix_backtest.csv \
  --max-rows 72 \
  --upstream-approval-decision APPROVE_FOR_REVIEW_ONLY_STAGING \
  --upstream-review-decision READY \
  --final-approval-decision APPROVE_DRY_RUN
```

Run the Step267 settings-write preview/export report:

```bash
python scripts/report_step267_researchsignal_profile_disabled_settings_write_preview.py
```

Run Step267 with an explicit Feature Store matrix and approval path:

```bash
python scripts/report_step267_researchsignal_profile_disabled_settings_write_preview.py \
  --matrix storage/features/research_feature_matrix_backtest.csv \
  --max-rows 72 \
  --upstream-approval-decision APPROVE_FOR_REVIEW_ONLY_STAGING \
  --upstream-review-decision READY \
  --final-approval-decision APPROVE_DRY_RUN
```

Step267 exports the following preview artifacts without writing settings:

```text
data/reports/step267_settings_write_preview.diff
data/reports/step267_settings_write_preview_candidate_settings.yaml
```

## Packaging Commands

Clean source handoff ZIP:

```bash
python scripts/build_source_package.py --output dist/crypto_ai_system_source_handoff.zip
```

Validation bundle ZIP:

```bash
python scripts/build_audit_bundle.py --output dist/crypto_ai_system_validation_bundle.zip
```

Source handoff ZIP excludes runtime outputs:

```text
data/reports/
data/stores/
storage/
dist/
*.zip
*.log
```

Validation bundle ZIP uses a separate root:

```text
crypto_ai_system_validation/
```

Source handoff ZIP uses:

```text
crypto_ai_system_source/
```

## Safety Policy

The following invariants must remain true through Step267:

```text
live_trading_allowed = false
order_routing_enabled = false
external_order_submission_performed = false
runtime_score_weights_mutated = false
settings_score_weights_mutated = false
settings_file_written = false
config_mutated = false
production_profile_auto_applied = false
auto_apply_selected_profile = false
selected_profile_written_to_settings = false
canonical_live_execution_port_performed = false
canonical_testnet_execution_port_performed = false
root_package_deletion_performed = false
root_package_deletion_deferred = true
missing_canonical_module_count = 2
```

`execution.live_executor` and `execution.testnet_executor` are explicit disabled compatibility surfaces. They must not be ported into canonical live execution unless a future, separate, audited enablement track opens that work.

## Step Timeline Summary

### Step209~237 — Paper Execution Review-Only Chain

Step209~237 validates the v5 paper-execution review chain and produces operator review artifacts. It does not enable paper execution submission, adapter routing, shadow execution, live trading, or real Telegram sends.

Key command:

```bash
python run_step209_237_v5_chain_bootstrap.py
```

### Step238 — Runtime Packaging Repair

Repairs runtime/package setup and separates source handoff from validation output handling.

### Step239 — Legacy Root Package Boundary

Marks root-level `execution`, `trading`, and `research` as legacy compatibility packages. Canonical implementation remains under:

```text
src/crypto_ai_system
```

### Step240~243 — Legacy Import Retirement Planning

Plans direct root import retirement, manual mappings, and canonical port groups. These steps are planning/review-only and do not delete root packages.

### Step244~251 — Canonical Port Batches

Ports available root modules to canonical modules while keeping wrappers and safety boundaries.

Ported areas include:

```text
execution.retry_policy
execution.live_guard
execution.order_executor
execution.reconciler
trading.atr
trading.paper_report
trading.paper_engine
trading.position_sizing
trading.trading_cycle
research.research_engine
research.decision_engine
research.scoring
research.scenario
```

### Step252~253 — Thin Wrapper Conversion

Plans and converts ready root modules into thin compatibility wrappers. Root package deletion remains deferred.

### Step254 — Missing Canonical Module Disposition

Classifies remaining missing canonical modules. The two retained missing modules are:

```text
execution.live_executor
execution.testnet_executor
```

### Step255~256 — Execution Support and Paper/Research V1 Ports

Ports execution support and paper/research v1 modules while preserving disabled execution boundaries.

### Step257 — Deferred Execution Stub Policy

Locks `execution.live_executor` and `execution.testnet_executor` as explicit disabled compatibility surfaces.

Expected invariant:

```text
missing_canonical_module_count = 2
```

### Step257.1 — Plain Checkout Dependency/Packaging Hotfix

Fixes plain checkout import failure for `execution.testnet_executor`, moves runtime dependencies into `pyproject.toml`, separates dev dependencies, and clarifies source-vs-validation ZIP packaging.

### Step258 — Feature Store → ResearchSignal Permission Gate

Connects additional data groups to Feature Store matrices, ResearchSignal v2 score components, and Trading Bot permission gate.

Additional data groups:

```text
binance_derivatives_features
exchange_flow_features
etf_flow_features
stablecoin_liquidity_features
```

Permission outputs:

```text
allow_long
allow_short
allow_new_position
risk_level: normal / reduced / blocked
risk_warnings
block_reasons
```

### Step259 — ResearchSignal Weight Calibration

Adds score-weight profile comparison and permission distribution reporting.

Profiles:

```text
baseline_step258
price_structure_dominant
flow_confirmed
liquidity_risk_guarded
```

Telegram daily report receives an `[Extra Data Summary]` section.

### Step260 — Review-Only Calibration Candidate Selection

Runs calibration against stored Feature Store matrices where available. Synthetic fallback is allowed only for shape/test validation and cannot select a production candidate.

```text
auto_apply_selected_profile = false
selected_profile_write_enabled = false
```

### Step261 — Manual Approval Packet

Creates a manual approval packet for the Step260 production candidate, when one exists. Approval packet generation does not apply score weights.

Statuses:

```text
pending_manual_approval
no_candidate_available
blocked_by_review_policy
```

### Step262 — Approval Intake Validator

Validates manual approval intake decisions:

```text
APPROVE_FOR_REVIEW_ONLY_STAGING
REJECT
REQUEST_MORE_DATA
```

Approval is for review-only staging handoff, not runtime application.

### Step263 — Review-Only Staging Handoff

Creates a staging handoff packet only when Step262 accepted review-only staging and a candidate exists.

Statuses:

```text
ready_for_pre_apply_review
blocked_by_approval_intake
invalid_source_intake
```

### Step264 — Pre-Apply Review Validator

Validates manual pre-apply decisions:

```text
READY
REJECT
REQUEST_MORE_DATA
```

`READY` means ready for disabled pre-apply review only. It does not apply weights.

### Step265 — Disabled Apply Dry-Run

Builds a dry-run diff between:

```text
current: research.score_weights
candidate: research.score_weight_profiles[production_candidate_profile]
```

It creates a disabled mutation plan but never writes it.

Statuses:

```text
ready_disabled_apply_dry_run
blocked_by_pre_apply_review
invalid_source_pre_apply_review
```

### Step266 — Final Manual Apply Approval Validator

Validates final manual decisions for the Step265 disabled dry-run packet:

```text
APPROVE_DRY_RUN
REJECT
REQUEST_MORE_DATA
```

`APPROVE_DRY_RUN` records manual approval of the disabled dry-run packet only. It does not apply the candidate profile, write settings, mutate runtime score weights, enable order routing, or submit orders.

Approval requires:

```text
source_dry_run_status = ready_disabled_apply_dry_run
source_ready_for_disabled_apply_dry_run = true
candidate_available = true
production_candidate_profile != null
candidate_weights_present = true
mutation_plan_write_enabled = false
mutation_plan_apply_enabled = false
```

### Step267 — Disabled Settings-Write Preview/Export

```text
Step266 final approval record
→ disabled settings-write preview/export packet
→ exact config/settings.yaml diff artifact
→ candidate settings.yaml export
→ score_weights mutation and config write remain blocked
```

Step267 is still review/export-only. It does not write `config/settings.yaml`, mutate runtime score weights, enable order routing, or send Telegram messages.

## Latest Report Files

```text
STEP267_RESEARCHSIGNAL_PROFILE_DISABLED_SETTINGS_WRITE_PREVIEW_REPORT.md
STEP266_RESEARCHSIGNAL_PROFILE_FINAL_APPLY_APPROVAL_VALIDATOR_REPORT.md
STEP266_OPERATIONAL_FLOW_REPAIR_REPORT.md
VALIDATION_REPORT_STEP267.md
VALIDATION_REPORT_STEP266.md
VALIDATION_SUMMARY_STEP267.json
VALIDATION_SUMMARY_STEP266.json
docs/STEP267_RESEARCHSIGNAL_PROFILE_DISABLED_SETTINGS_WRITE_PREVIEW.md
docs/STEP266_RESEARCHSIGNAL_PROFILE_FINAL_APPLY_APPROVAL_VALIDATOR.md
docs/STEP266_OPERATIONAL_FLOW_REPAIR.md
```

Generated runtime reports are intentionally excluded from clean source handoff and included only in the validation bundle:

```text
data/reports/step267_researchsignal_profile_disabled_settings_write_preview_report.json
storage/latest/step267_researchsignal_profile_disabled_settings_write_preview_latest.json
data/reports/step267_settings_write_preview.diff
data/reports/step267_settings_write_preview_candidate_settings.yaml
```

## Historical Core Commands

Earlier research/trading pipeline commands remain available for compatibility:

```bash
python run_full_cycle.py
python run_operational_dry_run.py
python run_spreadsheet_sync.py
python run_limited_live_readiness_report.py
python run_research_bot.py
python run_trading_cycle.py
python run_additional_data_collector.py
python run_step161_extra_data_validation.py
python run_step162_feature_research_validation.py
python run_step164_permission_telegram_validation.py
```

## Next Step

Recommended Step268:

```text
Step267 settings-write preview/export packet
→ disabled settings-write export integrity validator
→ validate candidate YAML hash and unified diff artifact
→ still block score_weights mutation and config writes
```

### Step268 — Auditable Shadow/Paper Feedback Loop Hardening

Step268 extends the review-only approval/settings preview chain into an auditable shadow/paper closed loop. The goal is not live trading. The goal is complete lineage from data/feature snapshots through ResearchSignal, manual approval, Trading Decision, PreOrderRiskGate, paper execution, reconciliation, outcome, and feedback-cycle artifacts.

Key Step268 boundaries:

- live trading remains disabled
- testnet signed order submission remains disabled
- settings write remains disabled
- score_weights mutation remains blocked
- missing approval/source artifacts fail closed and are not auto-regenerated
- settings preview diff is based only on actual `config/settings.yaml` file bytes
- `USE_RESEARCH_SIGNAL_GATE=true` blocks missing/stale/invalid ResearchSignal instead of falling back to legacy signal logic
- fallback/synthetic/sample data is recorded and is not eligible for live-candidate promotion

New/updated Step268 surfaces:

- `src/crypto_ai_system/features/research_feature_matrix.py` creates Step268 feature-store manifests with `feature_snapshot_id`, `data_snapshot_id`, `feature_matrix_sha256`, `source_bundle_sha256`, source file hashes, fallback/synthetic/sample flags, and stale-source counts.
- `src/crypto_ai_system/research/research_signal_builder.py` adds ResearchSignal lineage fields while preserving the existing Step259 `version` value for backward compatibility.
- `src/crypto_ai_system/trading/pre_order_risk_gate.py` adds a canonical PreOrderRiskGate skeleton for shadow/paper review chains.
- `src/crypto_ai_system/feedback/paper_lifecycle_outcome_store.py` records canonical order/outcome IDs and extended outcome metrics; source artifact regeneration is explicit-only.
- `tests/test_step268_auditable_shadow_paper_feedback_loop.py` locks the Step268 fail-closed behavior.

Focused Step268 validation:

```bash
python -m compileall -q src config tests
pytest -q tests/test_step267_*.py
pytest -q tests/test_step268_*.py tests/test_step269_*.py
pytest -q tests/test_step258_*.py tests/test_step259_*.py tests/test_step260_*.py tests/test_step261_*.py tests/test_step262_*.py tests/test_step263_*.py tests/test_step264_*.py tests/test_step265_*.py tests/test_step266_*.py tests/test_step267_*.py tests/test_step268_*.py tests/test_step269_*.py
```


### Step269 — Regression Hardening + Source-Lineage Cleanup

Step269 keeps the Step268 safety boundaries intact and fixes the remaining handoff issues before any testnet work is considered. It does not enable testnet, live trading, settings writes, score-weight mutation, external order submission, or API-key access.

Key Step269 changes:

- Package/config/README versions were aligned to Step269 before Step270 advanced the package label.
- Step214~216 review chain source generation is explicit through an `allow_source_regeneration` flag in tests/runners; validators fail closed when expected result artifacts are missing.
- Step261 approval packet validation now requires a real source Step260 report path and SHA256; packets without a source report fail validation.
- Feature Store manifest source files no longer self-reference the persisted Research Feature Matrix when upstream feature group files are available.
- Step214~216 timestamps now use canonical UTC `YYYY-MM-DDTHH:MM:SSZ`.
- Generated cache files are excluded from the handoff ZIP.

Focused Step269 validation:

```bash
python -m compileall -q src config tests
pytest -q tests/test_step209_237_v5_chain_bootstrap.py tests/test_step213_v5_paper_lifecycle_outcome_store.py tests/test_step214_v5_paper_feedback_integration_report.py tests/test_step215_v5_promotion_gate_v2_review_only.py tests/test_step216_v5_paper_execution_upgrade_readiness_review.py tests/test_step261_researchsignal_profile_manual_approval_packet.py tests/test_step267_*.py tests/test_step268_*.py tests/test_step269_*.py tests/test_step270_*.py tests/test_step271_*.py tests/test_step272_*.py tests/test_step273_*.py
pytest -q tests/test_step258_*.py tests/test_step259_*.py tests/test_step260_*.py tests/test_step261_*.py tests/test_step262_*.py tests/test_step263_*.py tests/test_step264_*.py tests/test_step265_*.py tests/test_step266_*.py tests/test_step267_*.py tests/test_step268_*.py tests/test_step269_*.py tests/test_step270_*.py tests/test_step271_*.py tests/test_step272_*.py tests/test_step273_*.py
```

Version source of truth for this package is `pyproject.toml`; runtime project step label is mirrored in `config/settings.yaml` under `project.version`.


### Step270 Raw Data Snapshot + Optional Data Health Gate

Step270 adds the raw data lineage layer that Step268/269 prepared for. The pipeline now creates a data snapshot manifest containing raw frame hashes, source file hashes, optional data health, missing/stale optional source counts, and a canonical `data_snapshot_id`. Feature Store manifests reference the data snapshot hash, and ResearchSignal carries the same lineage forward.

Optional BTC data groups now expose health metadata:

- Binance Futures derivatives
- Coin Metrics exchange flow
- Farside BTC ETF flow
- DefiLlama stablecoin liquidity

Required health fields include `source_age_sec`, `stale`, `neutral_due_to_missing`, `collector_status`, `collector_error`, and `last_success_utc`. Missing optional data can still score neutral in paper mode, but testnet/live candidate gates must block or reduce when optional source health is missing or stale.

Validation commands:

```bash
python -m compileall -q src config tests
pytest -q tests/test_step270_*.py
pytest -q tests/test_step258_*.py tests/test_step259_*.py tests/test_step260_*.py tests/test_step261_*.py tests/test_step262_*.py tests/test_step263_*.py tests/test_step264_*.py tests/test_step265_*.py tests/test_step266_*.py tests/test_step267_*.py tests/test_step268_*.py tests/test_step269_*.py tests/test_step270_*.py
```

Version source of truth for this package is `pyproject.toml`; runtime project step label is mirrored in `config/settings.yaml` under `project.version`.


## Step271 status — Canonical Decision/Risk/Order ID Chain

Current readiness remains **paper possible**. Step271 does not enable signed testnet or live trading.

Step271 adds a canonical ID chain from ResearchSignal-derived decision metadata through paper order intent, simulated execution, reconciliation, outcome, and feedback cycle:

```text
research_signal_id -> decision_id -> risk_gate_id -> order_intent_id -> execution_id -> reconciliation_id -> outcome_id -> feedback_cycle_id
```

The chain is generated upstream at paper dry-run order-intent creation instead of being backfilled only at outcome time. Legacy `dry_run_order_intent_id` and `simulated_order_id` remain as compatibility aliases, but the canonical fields are now emitted and validated.

Focused validation commands:

```bash
python -m compileall -q src config tests
pytest -q tests/test_step271_*.py
pytest -q tests/test_step258_*.py tests/test_step259_*.py tests/test_step260_*.py tests/test_step261_*.py tests/test_step262_*.py tests/test_step263_*.py tests/test_step264_*.py tests/test_step265_*.py tests/test_step266_*.py tests/test_step267_*.py tests/test_step268_*.py tests/test_step269_*.py tests/test_step270_*.py tests/test_step271_*.py
```


## Step272 status — Paper Reconciliation Evidence Hardening

Current readiness remains **paper possible**. Step272 does not enable signed testnet or live trading.

Step272 hardens the paper lifecycle reconciliation evidence created after the canonical Step271 ID chain. Each simulated paper lifecycle summary now records:

- `expected_order_intent`
- `simulated_execution`
- `simulated_fill`
- `position_delta`
- `fee_model`
- `slippage_model`
- `reconciliation_status`
- `reconciliation_mismatch`
- `mismatch_reasons`
- `reconciliation_evidence_hash`

The outcome store carries the same evidence forward and validators fail if reconciliation evidence is missing, hash-invalid, or mismatched. This remains review-only/paper evidence; it is not testnet or live approval.

Validation commands:

```bash
python -m compileall -q src config tests
pytest -q tests/test_step272_*.py
pytest -q tests/test_step211_v5_paper_execution_dry_run_bridge.py tests/test_step212_v5_simulated_paper_order_lifecycle.py tests/test_step213_v5_paper_lifecycle_outcome_store.py tests/test_step271_*.py tests/test_step272_*.py
pytest -q tests/test_step258_*.py tests/test_step259_*.py tests/test_step260_*.py tests/test_step261_*.py tests/test_step262_*.py tests/test_step263_*.py tests/test_step264_*.py tests/test_step265_*.py tests/test_step266_*.py tests/test_step267_*.py tests/test_step268_*.py tests/test_step269_*.py tests/test_step270_*.py tests/test_step271_*.py tests/test_step272_*.py
```


## Step273 status — Signed Testnet Adapter Contract Preflight

Current readiness remains **paper possible**. Step273 does **not** submit signed testnet orders and does **not** access API keys or secret files. It only defines the pre-testnet adapter contract and fail-closed readiness checks required before any future signed testnet stage can be considered.

Step273 adds:

- `ExchangeAdapter` contract/capability metadata
- disabled `place_order` / `cancel_order` contract behavior
- metadata-only testnet secret policy validation
- live-key and non-testnet base URL blockers
- manual signed approval validation
- venue preflight checks for balance, position, open orders, orderbook, fee, slippage, and min order size contracts
- signed testnet preflight output with `ready_for_signed_testnet_execution=false` by design

The safety invariant is:

```text
contract_review_ready may become true
ready_for_signed_testnet_execution remains false
testnet_order_submission_allowed remains false
external_order_submission_performed remains false
```

Focused validation commands:

```bash
python -m compileall -q src config tests
pytest -q tests/test_step273_*.py
pytest -q tests/test_step258_*.py tests/test_step259_*.py tests/test_step260_*.py tests/test_step261_*.py tests/test_step262_*.py tests/test_step263_*.py tests/test_step264_*.py tests/test_step265_*.py tests/test_step266_*.py tests/test_step267_*.py tests/test_step268_*.py tests/test_step269_*.py tests/test_step270_*.py tests/test_step271_*.py tests/test_step272_*.py tests/test_step273_*.py
```

## Step274 status — Testnet Secret Intake Stub and Venue Capability Evidence

Current readiness remains **paper possible**. Step274 does **not** enable signed testnet execution, does **not** read API keys, does **not** create secret files, and does **not** submit orders.

Step274 adds review-only preflight evidence around the Step273 signed testnet adapter contract:

- metadata-only testnet key intake stub
- metadata-only secret manager contract
- live key fingerprint blocker
- venue capability evidence artifact for balance, positions, open orders, orderbook, fee estimate, slippage estimate, and min order size validation
- manual signed approval hash linkage into the preflight artifact
- persisted signed testnet preflight artifact with `ready_for_signed_testnet_execution=false`
- blocked `place_order` probe evidence showing no external order submission happened

The Step274 invariant is:

```text
contract_review_ready may become true
ready_for_signed_testnet_execution remains false
testnet_order_submission_allowed remains false
external_order_submission_performed remains false
secret_value_access_allowed remains false
```

Focused validation commands:

```bash
python -m compileall -q src config tests
pytest -q tests/test_step274_*.py
pytest -q tests/test_step273_*.py tests/test_step274_*.py
pytest -q tests/test_step258_*.py tests/test_step259_*.py tests/test_step260_*.py tests/test_step261_*.py tests/test_step262_*.py tests/test_step263_*.py tests/test_step264_*.py tests/test_step265_*.py tests/test_step266_*.py tests/test_step267_*.py tests/test_step268_*.py tests/test_step269_*.py tests/test_step270_*.py tests/test_step271_*.py tests/test_step272_*.py tests/test_step273_*.py tests/test_step274_*.py
```

## Step275 status — Signed Testnet Gate, Execution Still Disabled

Current readiness remains **paper possible**. Step275 does **not** enable signed testnet execution and does **not** submit testnet or live orders.

Step275 adds a review-only signed-testnet gate that links:

- Step274 signed testnet preflight artifact hash
- metadata-only testnet key intake validation
- venue capability evidence validation
- manual signed approval validation
- hard risk caps for max notional, daily order count, daily loss, and consecutive losses
- manual kill-switch state
- reconciliation mismatch state

The Step275 invariant is:

```text
signed_testnet_gate.gate_review_ready may become true
ready_for_signed_testnet_execution remains false
testnet_order_submission_allowed remains false
external_order_submission_performed remains false
place_order_enabled remains false
signed_order_executor_enabled remains false
```

Focused validation commands:

```bash
python -m compileall -q src config tests
pytest -q tests/test_step275_*.py
pytest -q tests/test_step273_*.py tests/test_step274_*.py tests/test_step275_*.py
pytest -q tests/test_step258_*.py tests/test_step259_*.py tests/test_step260_*.py tests/test_step261_*.py tests/test_step262_*.py tests/test_step263_*.py tests/test_step264_*.py tests/test_step265_*.py tests/test_step266_*.py tests/test_step267_*.py tests/test_step268_*.py tests/test_step269_*.py tests/test_step270_*.py tests/test_step271_*.py tests/test_step272_*.py tests/test_step273_*.py tests/test_step274_*.py tests/test_step275_*.py
```

## Step276 status — Signed Testnet Execution Readiness Packet, Still No Order Submission

Current readiness remains **paper possible**. Step276 does **not** enable signed testnet execution, does **not** submit testnet orders, does **not** read API key values, and does **not** enable `place_order`.

Step276 adds a review-only execution readiness packet that links:

- Step275 signed testnet gate artifact hash
- operator-signed execution readiness approval
- testnet execution session id
- per-order hard cap and daily hard cap re-validation
- manual kill switch re-check
- venue capability evidence freshness validation
- reconciliation mismatch zero validation
- disabled execution invariants for `place_order`, signed order executor, and external submission

The Step276 invariant is:

```text
execution_readiness_packet.packet_review_ready may become true
ready_for_signed_testnet_execution remains false
testnet_order_submission_allowed remains false
external_order_submission_performed remains false
place_order_enabled remains false
signed_order_executor_enabled remains false
```

Focused validation commands:

```bash
python -m compileall -q src config tests
pytest -q tests/test_step276_*.py
pytest -q tests/test_step273_*.py tests/test_step274_*.py tests/test_step275_*.py tests/test_step276_*.py
pytest -q tests/test_step258_*.py tests/test_step259_*.py tests/test_step260_*.py tests/test_step261_*.py tests/test_step262_*.py tests/test_step263_*.py tests/test_step264_*.py tests/test_step265_*.py tests/test_step266_*.py tests/test_step267_*.py tests/test_step268_*.py tests/test_step269_*.py tests/test_step270_*.py tests/test_step271_*.py tests/test_step272_*.py tests/test_step273_*.py tests/test_step274_*.py tests/test_step275_*.py tests/test_step276_*.py
```

## Step277 status — Signed Testnet Dry-Run Session Recorder, Still No External Submission

Current readiness remains **paper possible**. Step277 does **not** enable signed testnet execution, does **not** submit testnet orders, does **not** call `place_order`, and does **not** access API key values.

Step277 adds a review-only dry-run session recorder that links:

- Step276 signed testnet execution readiness packet hash
- operator dry-run-only acknowledgement
- testnet execution session id
- would-submit order payload rendering
- pre-submit checklist evidence
- session event log
- session close report
- disabled execution invariants for `place_order`, signed order executor, external submission, and adapter place-order calls

The Step277 invariant is:

```text
signed_testnet_dry_run_session_recorder.session_review_ready may become true
ready_for_signed_testnet_execution remains false
testnet_order_submission_allowed remains false
external_order_submission_performed remains false
place_order_enabled remains false
signed_order_executor_enabled remains false
adapter_place_order_called remains false
```

Focused validation commands:

```bash
python -m compileall -q src config tests
pytest -q tests/test_step278_*.py
pytest -q tests/test_step273_*.py tests/test_step274_*.py tests/test_step275_*.py tests/test_step276_*.py tests/test_step277_*.py tests/test_step278_*.py
pytest -q tests/test_step258_*.py tests/test_step259_*.py tests/test_step260_*.py tests/test_step261_*.py tests/test_step262_*.py tests/test_step263_*.py tests/test_step264_*.py tests/test_step265_*.py tests/test_step266_*.py tests/test_step267_*.py tests/test_step268_*.py tests/test_step269_*.py tests/test_step270_*.py tests/test_step271_*.py tests/test_step272_*.py tests/test_step273_*.py tests/test_step274_*.py tests/test_step275_*.py tests/test_step276_*.py tests/test_step277_*.py tests/test_step278_*.py
```

## Step278 status — Signed Testnet Read-Only Venue Probe Session, Still No Order Submission

Current readiness remains **paper possible**. Step278 does **not** enable signed testnet execution, does **not** submit testnet orders, does **not** call `place_order` or `cancel_order`, and does **not** access API key values.

Step278 adds a review-only venue probe session that links:

- Step277 signed testnet dry-run session recorder hash
- operator read-only probe acknowledgement
- testnet execution session id
- balance read probe
- position read probe
- open orders read probe
- orderbook read probe
- fee estimate probe
- slippage estimate probe
- min order validation probe
- fetch order read-only probe
- place/cancel order disabled contract evidence
- probe event log and close report

The Step278 invariant is:

```text
signed_testnet_read_only_venue_probe_session.probe_session_review_ready may become true
ready_for_signed_testnet_execution remains false
testnet_order_submission_allowed remains false
external_order_submission_performed remains false
place_order_enabled remains false
cancel_order_enabled remains false
signed_order_executor_enabled remains false
adapter_place_order_called remains false
adapter_cancel_order_called remains false
```

Focused validation commands:

```bash
python -m compileall -q src config tests
pytest -q tests/test_step278_*.py
pytest -q tests/test_step273_*.py tests/test_step274_*.py tests/test_step275_*.py tests/test_step276_*.py tests/test_step277_*.py tests/test_step278_*.py
pytest -q tests/test_step258_*.py tests/test_step259_*.py tests/test_step260_*.py tests/test_step261_*.py tests/test_step262_*.py tests/test_step263_*.py tests/test_step264_*.py tests/test_step265_*.py tests/test_step266_*.py tests/test_step267_*.py tests/test_step268_*.py tests/test_step269_*.py tests/test_step270_*.py tests/test_step271_*.py tests/test_step272_*.py tests/test_step273_*.py tests/test_step274_*.py tests/test_step275_*.py tests/test_step276_*.py tests/test_step277_*.py tests/test_step278_*.py
```


## Step279 - Read-Only Venue Probe Result Validator + Testnet Promotion Blocker

Status: review-only / paper-safe. Step279 validates the Step278 read-only venue probe session and renders a probe result summary plus a signed testnet promotion blocker. Even when all read-only probes are valid and fresh, signed testnet execution and order submission remain disabled until a later explicit signed execution step is introduced.

Safety invariants:

```text
live trading disabled
testnet signed order disabled
place_order disabled
cancel_order disabled
signed testnet promotion blocked by design
external order submission not performed
API key value access disabled
settings write disabled
score_weights mutation blocked
```

Focused validation:

```bash
pytest -q tests/test_step279_*.py
pytest -q tests/test_step273_*.py tests/test_step274_*.py tests/test_step275_*.py tests/test_step276_*.py tests/test_step277_*.py tests/test_step278_*.py tests/test_step279_*.py
pytest -q tests/test_step258_*.py tests/test_step259_*.py tests/test_step260_*.py tests/test_step261_*.py tests/test_step262_*.py tests/test_step263_*.py tests/test_step264_*.py tests/test_step265_*.py tests/test_step266_*.py tests/test_step267_*.py tests/test_step268_*.py tests/test_step269_*.py tests/test_step270_*.py tests/test_step271_*.py tests/test_step272_*.py tests/test_step273_*.py tests/test_step274_*.py tests/test_step275_*.py tests/test_step276_*.py tests/test_step277_*.py tests/test_step278_*.py tests/test_step279_*.py
```


## Step280 - Full Regression Runtime Hygiene

Status: review-only / paper-safe. Step280 replaces the fragile monolithic full-test CI gate with a chunked full-regression runner that emits suite-level progress and writes a runtime report. It also fixes a full-regression state leak where an unrelated latest ResearchSignal file could override isolated legacy research-result decision tests.

Safety invariants:

```text
live trading disabled
testnet signed order disabled
signed testnet promotion blocked
external order submission not performed
API key value access disabled
settings write disabled
score_weights mutation blocked
```

Validation commands:

```bash
PYTHONPATH=src python -m compileall -q src config tests
PYTHONPATH=src pytest -q tests/test_step280_*.py
PYTHONPATH=src python scripts/run_step280_full_regression.py --durations 10
PYTHONPATH=src pytest -q tests/test_step258_*.py tests/test_step259_*.py tests/test_step260_*.py tests/test_step261_*.py tests/test_step262_*.py tests/test_step263_*.py tests/test_step264_*.py tests/test_step265_*.py tests/test_step266_*.py tests/test_step267_*.py tests/test_step268_*.py tests/test_step269_*.py tests/test_step270_*.py tests/test_step271_*.py tests/test_step272_*.py tests/test_step273_*.py tests/test_step274_*.py tests/test_step275_*.py tests/test_step276_*.py tests/test_step277_*.py tests/test_step278_*.py tests/test_step279_*.py tests/test_step280_*.py
```

The Step280 JSON runtime report is written to:

```text
data/reports/step280_full_regression_runtime_hygiene_report.json
```

## Step281 - Explicit Signed Testnet Execution Approval Packet

Status: review-only / paper-safe. Step281 creates an explicit signed testnet execution approval packet that requires the Step279 read-only venue probe result summary and the Step280 full-regression runtime report. It also requires operator-signed execution approval, manual risk acceptance, and a bounded testnet execution scope. This is still not an execution step.

Safety invariants:

```text
live trading disabled
testnet signed order disabled
signed testnet promotion blocked
ready_for_signed_testnet_execution false
testnet_order_submission_allowed false
external order submission not performed
place_order disabled
cancel_order disabled
signed order executor disabled
API key value access disabled
settings write disabled
score_weights mutation blocked
```

Focused validation:

```bash
PYTHONPATH=src python -m compileall -q src config tests
PYTHONPATH=src pytest -q tests/test_step281_*.py
PYTHONPATH=src pytest -q tests/test_step273_*.py tests/test_step274_*.py tests/test_step275_*.py tests/test_step276_*.py tests/test_step277_*.py tests/test_step278_*.py tests/test_step279_*.py tests/test_step280_*.py tests/test_step281_*.py
PYTHONPATH=src pytest -q tests/test_step258_*.py tests/test_step259_*.py tests/test_step260_*.py tests/test_step261_*.py tests/test_step262_*.py tests/test_step263_*.py tests/test_step264_*.py tests/test_step265_*.py tests/test_step266_*.py tests/test_step267_*.py tests/test_step268_*.py tests/test_step269_*.py tests/test_step270_*.py tests/test_step271_*.py tests/test_step272_*.py tests/test_step273_*.py tests/test_step274_*.py tests/test_step275_*.py tests/test_step276_*.py tests/test_step277_*.py tests/test_step278_*.py tests/test_step279_*.py tests/test_step280_*.py tests/test_step281_*.py
```


## Step282 - Canonical Status Sync and Runtime Artifact Hygiene

Status: review-only / paper-safe. Step282 repairs canonical package status wording and verifies that README, `config/settings.yaml`, `pyproject.toml`, CI workflow, and packaging scripts describe the same disabled execution posture. It also documents the source handoff versus validation bundle boundary so runtime artifacts are not shipped as source.

Safety invariants:

```text
live trading disabled
signed testnet execution disabled
ready_for_signed_testnet_execution false
testnet_order_submission_allowed false
external order submission not performed
place_order disabled
cancel_order disabled
signed order executor disabled
API key value access disabled
secret file access/creation disabled
settings write disabled
score_weights mutation blocked
automatic promotion blocked
```

Validation commands:

```bash
PYTHONPATH=src pytest -q tests/test_step282_*.py
PYTHONPATH=src python scripts/status_consistency_checker.py
```

## Step286 - ResearchSignal Feature Lineage Fix

Status: review-only / paper-safe. Step286 fixes the ResearchSignal creation order so the live feature matrix manifest is generated before `build_research_signal()`. The latest ResearchSignal must now carry non-empty `data_snapshot_id`, `feature_snapshot_id`, `feature_matrix_sha256`, and `source_bundle_sha256` whenever price/feature data are valid enough to create a signal.

Required lineage:

```text
data_snapshot_id
→ feature_snapshot_id
→ research_signal_id
→ source_bundle_sha256 / feature_matrix_sha256
```

Validation commands:

```bash
PYTHONPATH=src pytest -q tests/test_step286_*.py
PYTHONPATH=src pytest -q tests/test_step258_*.py tests/test_step268_*.py tests/test_step270_*.py tests/test_step286_*.py
```
