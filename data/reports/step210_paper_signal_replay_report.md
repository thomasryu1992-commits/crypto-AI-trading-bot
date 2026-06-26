# Step210 v5 Paper Signal Replay

Step210 replays Step209 observation queue candidates on local BTC price CSV data.
It creates replay evidence only and does not create paper orders, call adapters, send Telegram messages, or enable live trading.

## Summary
- status: `STEP210_V5_PAPER_SIGNAL_REPLAY_OK`
- queue_item_count: 3
- eligible_queue_item_count: 3
- replay_event_count: 387
- replay_summary_count: 3
- review_summary_count: 0
- watchlist_summary_count: 3
- blocked_summary_count: 0
- paper_order_execution_enabled: False
- paper_trade_execution_enabled: False
- auto_strategy_promotion: False
- live_order_executed: False

## Candidate summaries
- `15m_RR4_SHORT` SHORT 15m RR 4.0: status=PAPER_REPLAY_WATCHLIST, trades=129, expectancy=0.3654, pf=1.51, blockers=REPLAY_DRAWDOWN_ABOVE_LIMIT
- `15m_RR3_SHORT` SHORT 15m RR 3.0: status=PAPER_REPLAY_WATCHLIST, trades=129, expectancy=0.2491, pf=1.37, blockers=REPLAY_DRAWDOWN_ABOVE_LIMIT
- `15m_RR2.5_SHORT` SHORT 15m RR 2.5: status=PAPER_REPLAY_WATCHLIST, trades=129, expectancy=0.2026, pf=1.31, blockers=REPLAY_DRAWDOWN_ABOVE_LIMIT

## Policy
- Step210 is replay and observation only.
- `promotion_allowed` remains false for every candidate.
- Paper order execution and live execution remain disabled.
- External API calls and real adapter calls are not performed.
