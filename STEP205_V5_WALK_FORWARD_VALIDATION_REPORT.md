# Step205 v5 Walk-Forward Validation for Top Candidates

Step205 evaluates the Step204 ranked candidates with an in-sample / out-of-sample split.

## Purpose

- Re-test top ranked candidates outside the initial training window.
- Detect expectancy decay, low out-of-sample trade count, profit factor degradation, and drawdown worsening.
- Keep all candidates review-only.
- Do not perform auto-promotion or live execution.

## Safety Boundary

- `auto_strategy_promotion = False`
- `external_api_call_performed = False`
- `live_order_executed = False`
- `real_adapter_call_performed = False`
- `telegram_real_send = False`
- `production_cutover_executable = False`
- `live_mode_enable_allowed = False`

## Runner

```bash
python run_step205_v5_walk_forward_validation.py
```

Expected status:

```text
STEP205_V5_WALK_FORWARD_VALIDATION_OK
```


## Validation Result

```text
python run_step205_v5_walk_forward_validation.py
→ STEP205_V5_WALK_FORWARD_VALIDATION_OK
→ evaluated_candidate_count: 10
→ review_candidate_count: 0
→ watchlist_candidate_count: 9
→ blocked_candidate_count: 1
→ walk_forward_execution_performed: True
→ auto_strategy_promotion: False
→ external_api_call_performed: False
→ live_order_executed: False
→ telegram_real_send: False
```

Selected regression tests:

```text
PYTHONPATH=src PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q   tests/test_step201_v5_gap_strategy_revalidation.py   tests/test_step202_v5_real_api_response_validation.py   tests/test_step203_v5_strategy_backtest_matrix_execution.py   tests/test_step204_v5_backtest_result_ranking.py   tests/test_step205_v5_walk_forward_validation.py
→ 20 passed
```
