# Step201 v5 Strategy Backtest Revalidation Plan

## Status
- Status: `STEP201_V5_STRATEGY_BACKTEST_REVALIDATION_PLAN_OK`
- Scope: `plan_only_no_backtest_execution`
- Experiment count: 48
- Timeframes: 15m, 1h, 4h
- RR values: 2.0, 2.5, 3.0, 4.0
- Permission modes: price_structure_only, research_signal_v2_permission_gate

## Available data detected
- Price timeframes: 15m, 1h, 4h, 1d, 3d, 1w, 1M
- Feature files: storage/latest/research_signal.json, storage/latest/additional_feature_snapshot.json, storage/latest/research_snapshot.json

## Required comparison
Each comparison group must compare `price_structure_only` vs `research_signal_v2_permission_gate` under the same timeframe, RR, and side.

## Required metrics
- total_trades
- win_rate
- expectancy_r
- profit_factor
- max_drawdown_pct
- average_r
- mfe_r
- mae_r
- trade_frequency_per_day
- by_side
- by_market_regime

## Acceptance criteria
- Baseline and ResearchSignal-permission-gated mode must be compared within the same comparison group.
- A configuration with fewer than the minimum trade count is not eligible for live-paper candidate promotion.
- Candidate selection must consider expectancy R, drawdown, profit factor, and trade frequency together, not win rate alone.
- Long and short performance must be reviewed separately before enabling either side.
- No live execution, live adapter call, Telegram real send, or automatic strategy promotion is allowed in this planning step.

## First 8 planned experiments
- `BTX-0001` 15m RR 2.0 LONG / price_structure_only
- `BTX-0002` 15m RR 2.0 LONG / research_signal_v2_permission_gate
- `BTX-0003` 15m RR 2.0 SHORT / price_structure_only
- `BTX-0004` 15m RR 2.0 SHORT / research_signal_v2_permission_gate
- `BTX-0005` 15m RR 2.5 LONG / price_structure_only
- `BTX-0006` 15m RR 2.5 LONG / research_signal_v2_permission_gate
- `BTX-0007` 15m RR 2.5 SHORT / price_structure_only
- `BTX-0008` 15m RR 2.5 SHORT / research_signal_v2_permission_gate

## Safety boundary
- backtest_execution_performed: False
- live_order_executed: False
- real_adapter_call_performed: False
- telegram_real_send: False
