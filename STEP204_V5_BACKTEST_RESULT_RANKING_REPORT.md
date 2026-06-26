# Step204 v5 Backtest Result Ranking + Promotion Blocker Report

## Purpose

Step204 ranks the 24 Step203 strategy comparison groups and classifies each group into a review-only promotion candidate, watchlist, or blocked category.

This step does **not** promote any strategy automatically. It only creates a deterministic report for operator review.

## Inputs

- `storage/latest/step203_strategy_backtest_matrix_result.json`
- `data/reports/step203_strategy_backtest_matrix_metrics.json`
- `data/reports/step203_strategy_backtest_matrix_comparisons.json`

## Outputs

- `storage/latest/step204_backtest_result_ranking_latest.json`
- `data/reports/step204_backtest_result_ranking.csv`
- `data/reports/step204_backtest_result_ranking.json`
- `data/reports/step204_backtest_result_ranking_report.md`

## Classification Status

- `PROMOTION_CANDIDATE_REVIEW_ONLY`
- `WATCHLIST_NEEDS_REVALIDATION`
- `PROMOTION_BLOCKED`

## Blocker Rules

- Low trade count
- Expectancy below threshold
- Profit factor below threshold
- Drawdown above threshold
- Permission gate too restrictive
- Permission gate too weak
- Permission gate advantage not significant
- ResearchSignal gate underperformed price-structure-only mode

## Validation Summary

```text
ranked_candidate_count: 24
promotion_candidate_count: 2
watchlist_candidate_count: 16
blocked_candidate_count: 6
top_candidate_count: 10
external_api_call_performed: False
live_order_executed: False
telegram_real_send: False
```

## Safety Boundary

```text
auto_strategy_promotion: False
production_cutover_executable: False
live_mode_enable_allowed: False
external_api_call_performed: False
live_order_executed: False
real_adapter_call_performed: False
telegram_real_send: False
```

## Next Step

Step205 should build a walk-forward validation layer for the top-ranked candidates and compare in-sample vs out-of-sample performance.
