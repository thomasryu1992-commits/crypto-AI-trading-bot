# Step203 v5 Strategy Backtest Matrix Execution — Permission Gate ON/OFF Comparison

## Purpose
Step203 executes the Step201 strategy validation matrix on available local BTC price CSV files.

The comparison is intentionally limited to local historical CSV data and deterministic proxy permission rules. It does not call external APIs and it does not approve production trading.

## Matrix

- Timeframes: `15m`, `1h`, `4h`
- RR values: `2.0`, `2.5`, `3.0`, `4.0`
- Sides: `LONG`, `SHORT`
- Permission modes:
  - `price_structure_only`
  - `research_signal_v2_permission_gate`

Total experiments: `48`
Comparison groups: `24`

## Outputs

- `storage/latest/step203_strategy_backtest_matrix_result.json`
- `data/reports/step203_strategy_backtest_matrix_metrics.csv`
- `data/reports/step203_strategy_backtest_matrix_metrics.json`
- `data/reports/step203_strategy_backtest_matrix_comparisons.json`
- `data/reports/step203_strategy_backtest_matrix_report.md`

## Safety Boundary

- `external_api_call_performed = False`
- `live_order_executed = False`
- `real_adapter_call_performed = False`
- `telegram_real_send = False`
- `production_cutover_executable = False`
- `live_mode_enable_allowed = False`

## Interpretation Warning

Step203 is a local strategy matrix execution, not a trading recommendation. Rows with low trade count must not be promoted. Permission gate proxy rules must later be replaced by calibrated ResearchSignal v2 labels from the Feature Store.
