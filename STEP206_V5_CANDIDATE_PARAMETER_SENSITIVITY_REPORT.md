# Step206 v5 Candidate Parameter Sensitivity Test Report

## Summary

Step206 evaluates whether Step205 watchlist/top candidates are overfit to a single RR value or a single in-sample/out-of-sample split.

## Status

- Status: `STEP206_V5_CANDIDATE_PARAMETER_SENSITIVITY_OK`
- Evaluated candidates: 3
- Sensitivity variants: 27
- Robust review candidates: 2
- Watchlist candidates: 0
- Blocked candidates: 1

## Parameter grid

- RR offsets: [-0.5, 0.0, 0.5]
- Split ratios: [0.6, 0.7, 0.8]

## Outputs

- Variants JSON: `/mnt/data/work_step206/crypto_ai_system_step205_v5_walk_forward_validation/data/reports/step206_candidate_parameter_sensitivity_variants.json`
- Summary CSV: `/mnt/data/work_step206/crypto_ai_system_step205_v5_walk_forward_validation/data/reports/step206_candidate_parameter_sensitivity_summary.csv`
- Summary JSON: `/mnt/data/work_step206/crypto_ai_system_step205_v5_walk_forward_validation/data/reports/step206_candidate_parameter_sensitivity_summary.json`
- Markdown report: `/mnt/data/work_step206/crypto_ai_system_step205_v5_walk_forward_validation/data/reports/step206_candidate_parameter_sensitivity_report.md`
- Latest result: `/mnt/data/work_step206/crypto_ai_system_step205_v5_walk_forward_validation/storage/latest/step206_candidate_parameter_sensitivity_latest.json`

## Safety boundaries

- Parameter sensitivity execution performed: True
- Auto strategy promotion: False
- External API call performed: False
- Live order executed: False
- Real adapter call performed: False
- Telegram real send: False
- Production cutover executable: False
- Live mode enable allowed: False

## Policy

Robust candidates are review-only. They must still pass expanded out-of-sample tests, paper trading, and operator review before any promotion workflow can be considered.
