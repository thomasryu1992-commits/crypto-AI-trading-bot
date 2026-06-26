# Step206 v5 Candidate Parameter Sensitivity Test

## Status
- Status: `STEP206_V5_CANDIDATE_PARAMETER_SENSITIVITY_OK`
- Evaluated candidates: 3
- Sensitivity variants: 27
- Robust review candidates: 2
- Watchlist candidates: 0
- Blocked candidates: 1
- Auto strategy promotion: False
- Live order executed: False

## Parameter sweep
- RR offsets: -0.5, 0.0, 0.5
- Split ratios: 0.6, 0.7, 0.8

## Top sensitivity summaries
- #3 `15m_RR2.5_SHORT` PARAMETER_ROBUST_REVIEW_ONLY: pass_rate=1.00, exp_mean=0.6664, exp_std=0.1889, worst_dd=15.81, score=99.40, blockers=none
- #2 `15m_RR3_SHORT` PARAMETER_ROBUST_REVIEW_ONLY: pass_rate=0.67, exp_mean=0.8115, exp_std=0.1200, worst_dd=23.00, score=93.75, blockers=none
- #1 `15m_RR4_SHORT` PARAMETER_SENSITIVITY_BLOCKED: pass_rate=0.00, exp_mean=1.0459, exp_std=0.1410, worst_dd=23.77, score=73.72, blockers=PARAMETER_PASS_RATE_TOO_LOW

## Blocker summary
- NO_BLOCKER: 2
- PARAMETER_PASS_RATE_TOO_LOW: 1

## Policy
- Parameter robust candidates are review-only and must not be auto-promoted.
- This step detects overfitting to a single RR or split ratio.
- No external API call, venue adapter call, Telegram real send, or live order execution is performed.

