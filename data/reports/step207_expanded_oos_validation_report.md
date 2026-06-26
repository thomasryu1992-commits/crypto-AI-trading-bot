# Step207 v5 Expanded Out-of-Sample Validation

## Status
- Status: `STEP207_V5_EXPANDED_OOS_VALIDATION_OK`
- Evaluated candidates: 3
- OOS window results: 12
- Regime results: 12
- Review candidates: 3
- Watchlist candidates: 0
- Blocked candidates: 0
- Auto strategy promotion: False
- Live order executed: False

## Expanded OOS design
- OOS start ratios: 0.5, 0.6, 0.7, 0.8
- Regime buckets: trend_up, trend_down, high_volatility, low_volatility

## Candidate summaries
- #1 `15m_RR4_SHORT` EXPANDED_OOS_REVIEW_ONLY: window_pass=1.00, regime_pass=0.50, worst_exp=0.0000, worst_dd=23.00, score=98.69, blockers=none
- #2 `15m_RR3_SHORT` EXPANDED_OOS_REVIEW_ONLY: window_pass=1.00, regime_pass=0.50, worst_exp=0.0000, worst_dd=15.81, score=90.45, blockers=none
- #3 `15m_RR2.5_SHORT` EXPANDED_OOS_REVIEW_ONLY: window_pass=1.00, regime_pass=0.50, worst_exp=0.0000, worst_dd=13.67, score=82.05, blockers=none

## Policy
- Expanded OOS review candidates are not auto-promoted.
- Strategies must still pass paper trading and risk review before live cutover.
- No external API calls, live adapter calls, Telegram real sends, or live order execution are performed.
