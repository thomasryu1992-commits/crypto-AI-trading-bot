# Step208 v5 Paper Trading Candidate Registry

## Purpose
Step208 converts Step207 expanded out-of-sample review-only candidates into a paper-trading candidate registry.

This step does not execute paper trades, auto-promote strategies, call external APIs, send Telegram messages, or enable live trading.

## Inputs
- `storage/latest/step207_expanded_oos_validation_latest.json`
- `data/reports/step207_expanded_oos_summary.json`

If Step207 artifacts are missing, Step208 can regenerate Step207 locally.

## Added files
- `src/crypto_ai_system/backtest/paper_trading_candidate_registry.py`
- `backtest/paper_trading_candidate_registry.py`
- `run_step208_v5_paper_trading_candidate_registry.py`
- `tests/test_step208_v5_paper_trading_candidate_registry.py`
- `STEP208_V5_PAPER_TRADING_CANDIDATE_REGISTRY_REPORT.md`
- `STEP208_V5_BUILD_VALIDATION.json`

## Output artifacts
- `storage/latest/step208_paper_trading_candidate_registry_latest.json`
- `data/reports/step208_paper_trading_candidate_registry.json`
- `data/reports/step208_paper_trading_candidate_registry.csv`
- `data/reports/step208_paper_trading_candidate_registry_report.md`

## Registry policy
Candidates are classified into:
- `PAPER_CANDIDATE_REVIEW_ONLY`
- `PAPER_CANDIDATE_WATCHLIST`
- `PAPER_CANDIDATE_BLOCKED`

Review-only candidates are eligible only for paper observation. They are not promoted automatically and are not allowed to trade live.

## Paper observation requirements
- Minimum observation period: 28 days
- Minimum paper trades required: 20
- Required next validation: paper tracking result, live-slippage simulation, signal drift review, and manual strategy review

## Runner result
```text
PYTHONPATH=src python run_step208_v5_paper_trading_candidate_registry.py
→ STEP208_V5_PAPER_TRADING_CANDIDATE_REGISTRY_OK
→ candidate_count: 3
→ registry_review_count: 3
→ registry_watchlist_count: 0
→ registry_blocked_count: 0
→ paper_candidate_registry_created: True
→ paper_tracking_enabled: True
→ paper_trade_execution_enabled: False
→ auto_strategy_promotion: False
→ external_api_call_performed: False
→ live_order_executed: False
→ telegram_real_send: False
```

## Related tests
```text
PYTHONPATH=src PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q \
  tests/test_step201_v5_gap_strategy_revalidation.py \
  tests/test_step202_v5_real_api_response_validation.py \
  tests/test_step203_v5_strategy_backtest_matrix_execution.py \
  tests/test_step204_v5_backtest_result_ranking.py \
  tests/test_step205_v5_walk_forward_validation.py \
  tests/test_step206_v5_candidate_parameter_sensitivity.py \
  tests/test_step207_v5_expanded_oos_validation.py \
  tests/test_step208_v5_paper_trading_candidate_registry.py
→ 29 passed
```

## Safety boundary
- `paper_trade_execution_enabled = False`
- `auto_strategy_promotion = False`
- `external_api_call_performed = False`
- `live_order_executed = False`
- `real_adapter_call_performed = False`
- `telegram_real_send = False`
- `production_cutover_executable = False`
- `live_mode_enable_allowed = False`
