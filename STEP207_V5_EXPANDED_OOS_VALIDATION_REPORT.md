# Step207 v5 Expanded Out-of-Sample Validation Report

## Purpose
Step207 extends the Step206 parameter sensitivity review by validating remaining robust/watchlist strategy candidates across broader out-of-sample windows and simple market-regime buckets.

## Scope
- Load Step206 candidate sensitivity summaries.
- Evaluate top candidates across OOS start ratios: 0.50, 0.60, 0.70, 0.80.
- Evaluate candidate behavior across regime buckets: trend_up, trend_down, high_volatility, low_volatility.
- Produce review/watchlist/blocked classification.
- Preserve no-auto-promotion and no-live-execution safety boundaries.

## Outputs
- `storage/latest/step207_expanded_oos_validation_latest.json`
- `data/reports/step207_expanded_oos_window_results.json`
- `data/reports/step207_expanded_oos_regime_results.json`
- `data/reports/step207_expanded_oos_summary.csv`
- `data/reports/step207_expanded_oos_summary.json`
- `data/reports/step207_expanded_oos_validation_report.md`

## Validation
- `python run_step207_v5_expanded_oos_validation.py`
- `PYTHONPATH=src PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q tests/test_step207_v5_expanded_oos_validation.py`
- Step201~207 related chain tests passed.

## Safety
- `auto_strategy_promotion = False`
- `external_api_call_performed = False`
- `live_order_executed = False`
- `real_adapter_call_performed = False`
- `telegram_real_send = False`
- `production_cutover_executable = False`
- `live_mode_enable_allowed = False`
