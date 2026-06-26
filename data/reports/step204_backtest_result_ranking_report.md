# Step204 v5 Backtest Result Ranking + Promotion Blocker Report

## Status
- Status: `STEP204_V5_BACKTEST_RESULT_RANKING_OK`
- Ranked candidates: 24
- Promotion candidates: 2
- Watchlist candidates: 16
- Blocked candidates: 6
- Live order executed: False

## Top candidates
- #1 `15m_RR2_LONG` LONG 15m RR 2.0: PROMOTION_CANDIDATE_REVIEW_ONLY, score=61.05, preferred=research_signal_v2_permission_gate, blockers=none
- #2 `15m_RR2.5_LONG` LONG 15m RR 2.5: PROMOTION_CANDIDATE_REVIEW_ONLY, score=55.36, preferred=research_signal_v2_permission_gate, blockers=none
- #3 `15m_RR4_SHORT` SHORT 15m RR 4.0: WATCHLIST_NEEDS_REVALIDATION, score=68.57, preferred=research_signal_v2_permission_gate, blockers=DRAWDOWN_ABOVE_THRESHOLD
- #4 `4h_RR4_SHORT` SHORT 4h RR 4.0: WATCHLIST_NEEDS_REVALIDATION, score=56.86, preferred=research_signal_v2_permission_gate, blockers=DRAWDOWN_ABOVE_THRESHOLD
- #5 `15m_RR3_SHORT` SHORT 15m RR 3.0: WATCHLIST_NEEDS_REVALIDATION, score=48.93, preferred=research_signal_v2_permission_gate, blockers=DRAWDOWN_ABOVE_THRESHOLD
- #6 `1h_RR3_SHORT` SHORT 1h RR 3.0: WATCHLIST_NEEDS_REVALIDATION, score=46.38, preferred=research_signal_v2_permission_gate, blockers=DRAWDOWN_ABOVE_THRESHOLD
- #7 `4h_RR3_SHORT` SHORT 4h RR 3.0: WATCHLIST_NEEDS_REVALIDATION, score=44.55, preferred=research_signal_v2_permission_gate, blockers=DRAWDOWN_ABOVE_THRESHOLD
- #8 `15m_RR2.5_SHORT` SHORT 15m RR 2.5: WATCHLIST_NEEDS_REVALIDATION, score=42.87, preferred=research_signal_v2_permission_gate, blockers=DRAWDOWN_ABOVE_THRESHOLD
- #9 `1h_RR2.5_SHORT` SHORT 1h RR 2.5: WATCHLIST_NEEDS_REVALIDATION, score=42.00, preferred=research_signal_v2_permission_gate, blockers=DRAWDOWN_ABOVE_THRESHOLD
- #10 `4h_RR2_SHORT` SHORT 4h RR 2.0: WATCHLIST_NEEDS_REVALIDATION, score=39.94, preferred=research_signal_v2_permission_gate, blockers=DRAWDOWN_ABOVE_THRESHOLD

## Promotion blocker summary
- DRAWDOWN_ABOVE_THRESHOLD: 22
- EXPECTANCY_BELOW_THRESHOLD: 5
- NO_BLOCKER: 2
- PROFIT_FACTOR_BELOW_THRESHOLD: 5
- RESEARCH_SIGNAL_GATE_UNDERPERFORMED: 8

## Review policy
- This report does not promote any strategy automatically.
- Promotion candidates are review-only and still require walk-forward and paper trading validation.
- Low trade count, weak expectancy, excessive drawdown, or weak ResearchSignal advantage blocks promotion.
- No external API, venue adapter, Telegram real send, or live order execution is performed.

