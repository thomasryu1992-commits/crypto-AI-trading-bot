
## 9. Step162.2 Timestamp-Safe Feature Matrix Update

The Feature Matrix now separates live signal generation from backtest-safe historical evaluation.

New behavior:
- `live` mode: latest optional API data can be used only on the latest ResearchSignal row.
- `backtest` mode: optional data is merged only when `feature_timestamp <= price_timestamp`.
- The system writes both:
  - `research_feature_matrix_live.csv`
  - `research_feature_matrix_backtest.csv`
- `research_feature_matrix.csv` remains a live alias for backward compatibility.

This prevents future-data leakage during backtesting and regression tests while keeping live ResearchSignal generation usable with fresh Binance Futures and DefiLlama data.

Next priority: Step163 should connect ResearchSignal v2 `trade_permission` to the Trading Bot Permission Gate.


## 9. Step163 Trading Permission Gate Update

ResearchSignal v2 is now connected to the Trading Bot as the final trade permission gate.

Trading Bot must check these fields before opening a new position:

- `allow_long`
- `allow_short`
- `allow_new_position`
- `risk_level`: `normal / reduced / blocked`
- `position_size_multiplier`
- `block_reasons`
- `risk_warnings`

Decision rule:

```text
ResearchSignal v2 controls permission.
Price structure controls Entry / SL / TP.
Risk manager controls sizing.
```

New files:

- `src/crypto_ai_system/trading/permission_gate.py`
- `trading/permission_gate.py`
- `tests/test_step163_trading_permission_gate.py`

New env values:

```env
USE_RESEARCH_SIGNAL_GATE=true
RISK_LEVEL_REDUCED_POSITION_MULTIPLIER=0.50
RISK_LEVEL_BLOCKED_POSITION_MULTIPLIER=0.00
```

Next context:
Step164 should add permission-gate audit logs, Telegram signal messages including permission status, and paper trading performance split by risk level.

## 9. Step164 Permission Audit / Telegram Report Update

Step164 adds permission-gate observability after ResearchSignal v2 is connected to the Trading Bot.

New logic:
- Every trading cycle writes a permission audit row.
- The latest permission decision is saved separately for Telegram and daily reporting.
- Paper trading results are grouped by risk level: normal / reduced / blocked.
- Telegram summaries now include risk_level, allow_new_position, block_reasons, risk_warnings, and paper risk-level counts.

New files:
- `trading/permission_audit.py`
- `trading/paper_report.py`
- `run_step164_permission_telegram_validation.py`
- `tests/test_step164_permission_audit_telegram_report.py`

Next priority:
- Connect the upgraded Telegram summary to the scheduler.
- Run a full daily dry-run flow.
- Validate whether real API data produces correct normal / reduced / blocked decisions.


## Step258 Update

- Extra data collectors feed the Feature Store through timestamp-safe live/backtest research matrices.
- ResearchSignal v2 uses price direction, derivatives positioning, exchange flow, ETF flow, stablecoin liquidity, and risk components.
- Trading Bot consumes ResearchSignal v2 trade_permission as the hard permission gate before paper trade candidate creation.
- Live/testnet executors remain disabled compatibility surfaces; no canonical live execution port is performed.


## Step282 Canonical Status Sync / Runtime Artifact Hygiene Update

Step282 repairs package status drift after Step281. The current package status must be read from `README.md`, `config/settings.yaml`, `pyproject.toml`, and CI workflow together. Source handoff packages exclude runtime outputs under `storage/`, `data/reports/`, `data/stores/`, and `dist/`; validation bundles may include those runtime evidence paths separately.

Execution posture remains disabled: live trading, signed testnet execution, testnet order submission, external order submission, `place_order`, `cancel_order`, signed executors, API key value access, secret file access/creation, settings mutation, score weight mutation, and automatic promotion are all blocked.

## Step286 ResearchSignal Feature Lineage Fix Update

Step286 fixes the ResearchSignal creation order. The live feature matrix manifest is now created before ResearchSignal generation and injected into the latest feature snapshot. ResearchSignal v2 must carry `data_snapshot_id`, `feature_snapshot_id`, `feature_matrix_sha256`, and `source_bundle_sha256` when a signal is produced from a valid feature matrix.

This does not unlock signed testnet or live execution. It only strengthens lineage integrity for review-only, shadow, and paper-preparation stages.

## Step283~285 Registry Layer / Source QA / Data Snapshot Registry Hardening Update

Step283 adds an append-only canonical registry layer under `storage/registries/` with fail-closed damaged-registry handling. Missing registry files may be created, but damaged JSONL registries must not be silently regenerated. The first canonical registries are `source_registry.jsonl` and `data_snapshot_registry.jsonl`.

Step284 adds `Source QA` as a separate quality gate. Source QA verifies required price data, source bundle hashes, source metadata completeness, optional missing-source marking, and fallback/synthetic/sample blocks. Optional source failures may remain review-only or paper-only neutral, but missing price or unsafe source flags fail closed.

Step285 hardens Data Snapshot metadata with `hard_required_sources_present`, `optional_sources_missing`, `stale_source_count`, `fallback_flag`, `synthetic_flag`, `sample_flag`, `data_quality_status`, and `live_candidate_eligible`. Data Snapshot Registry records preserve the source ID list, timestamp range, quality status, source bundle hash, and snapshot hash.

This update does not change runtime settings and does not unlock signed testnet or live execution. It only improves auditability and data-quality traceability before future Decision Pipeline Registry and Market Thesis work.
