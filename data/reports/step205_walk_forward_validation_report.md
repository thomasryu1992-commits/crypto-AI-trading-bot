# Step205 v5 Walk-Forward Validation for Top Candidates

## Status
- Status: `STEP205_V5_WALK_FORWARD_VALIDATION_OK`
- Evaluated candidates: 10
- Review candidates: 0
- Watchlist candidates: 9
- Blocked candidates: 1
- Auto strategy promotion: False
- Live order executed: False

## Top walk-forward results
- #1 `15m_RR4_SHORT` SHORT 15m RR 4.0: WALK_FORWARD_WATCHLIST, test_exp=1.1776, test_trades=74, score=165.64, blockers=OUT_OF_SAMPLE_DRAWDOWN_ABOVE_THRESHOLD
- #2 `15m_RR3_SHORT` SHORT 15m RR 3.0: WALK_FORWARD_WATCHLIST, test_exp=0.9073, test_trades=74, score=147.74, blockers=none
- #3 `15m_RR2.5_SHORT` SHORT 15m RR 2.5: WALK_FORWARD_WATCHLIST, test_exp=0.7181, test_trades=74, score=123.10, blockers=none
- #4 `4h_RR4_SHORT` SHORT 4h RR 4.0: WALK_FORWARD_WATCHLIST, test_exp=0.6756, test_trades=64, score=96.91, blockers=OUT_OF_SAMPLE_DRAWDOWN_ABOVE_THRESHOLD
- #5 `1h_RR3_SHORT` SHORT 1h RR 3.0: WALK_FORWARD_WATCHLIST, test_exp=0.4614, test_trades=49, score=96.75, blockers=none
- #6 `4h_RR2_SHORT` SHORT 4h RR 2.0: WALK_FORWARD_WATCHLIST, test_exp=0.4214, test_trades=64, score=89.99, blockers=none
- #7 `1h_RR2.5_SHORT` SHORT 1h RR 2.5: WALK_FORWARD_WATCHLIST, test_exp=0.3571, test_trades=49, score=85.34, blockers=none
- #8 `4h_RR3_SHORT` SHORT 4h RR 3.0: WALK_FORWARD_WATCHLIST, test_exp=0.4626, test_trades=64, score=74.30, blockers=OUT_OF_SAMPLE_DRAWDOWN_ABOVE_THRESHOLD
- #9 `15m_RR2.5_LONG` LONG 15m RR 2.5: WALK_FORWARD_WATCHLIST, test_exp=0.0000, test_trades=21, score=10.33, blockers=OUT_OF_SAMPLE_EXPECTANCY_BELOW_THRESHOLD, OUT_OF_SAMPLE_PROFIT_FACTOR_BELOW_THRESHOLD
- #10 `15m_RR2_LONG` LONG 15m RR 2.0: WALK_FORWARD_BLOCKED, test_exp=-0.1429, test_trades=21, score=-27.10, blockers=OUT_OF_SAMPLE_EXPECTANCY_BELOW_THRESHOLD, OUT_OF_SAMPLE_PROFIT_FACTOR_BELOW_THRESHOLD, EXPECTANCY_DECAY_TOO_HIGH

## Blocker summary
- EXPECTANCY_DECAY_TOO_HIGH: 1
- NO_BLOCKER: 5
- OUT_OF_SAMPLE_DRAWDOWN_ABOVE_THRESHOLD: 3
- OUT_OF_SAMPLE_EXPECTANCY_BELOW_THRESHOLD: 2
- OUT_OF_SAMPLE_PROFIT_FACTOR_BELOW_THRESHOLD: 2

## Policy
- Walk-forward review candidates are not promoted automatically.
- A candidate must still pass expanded out-of-sample tests, paper trading, and operator review.
- No external API call, venue adapter call, Telegram real send, or live order execution is performed.

