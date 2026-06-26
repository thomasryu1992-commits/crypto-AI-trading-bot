# Step177 v5 — Strategy Feedback Engine + Promotion Gate v2

## Purpose

Step177 adds the v5 strategy feedback layer on top of the Live Learning Stores introduced in Step176.

The goal is to evaluate strategy performance from stored Signal / Decision / Execution / Outcome / Missed Trade records, generate strategy update candidates, and evaluate promotion eligibility without automatically applying changes to live trading.

## Added Modules

- `src/crypto_ai_system/feedback/label_generator.py`
- `src/crypto_ai_system/feedback/strategy_feedback_engine.py`
- `src/crypto_ai_system/feedback/shadow_strategy_evaluator.py`
- `src/crypto_ai_system/feedback/strategy_version_registry.py`
- `src/crypto_ai_system/feedback/strategy_promotion_gate.py`
- `src/crypto_ai_system/feedback/feedback_report_renderer.py`
- `src/crypto_ai_system/feedback/telegram_feedback_reporter.py`

Compatibility wrappers were also added under top-level `feedback/`.

## Core Rules

- The bot must not automatically change live strategy rules.
- Feedback can only generate candidates.
- Strategy versions must move through controlled states:
  - `candidate_created`
  - `paper_test`
  - `shadow_test`
  - `limited_live_test`
  - `approved_live`
  - `deprecated`
- Only `approved_live` strategy versions are allowed to create live OrderIntent in future stages.
- Even when Promotion Gate returns `approved_live`, `auto_live_apply` remains `false`.

## Promotion Gate Evidence

Promotion Gate v2 evaluates:

- Backtest evidence
  - walk-forward months
  - profit factor
  - expectancy
  - regime coverage
- Forward evidence
  - observation count
  - executable signal count
  - live/paper/shadow expectancy
  - profit factor
- Risk evidence
  - daily loss limit violation
  - reconciliation mismatch

Output decisions:

- `approved_live`
- `limited_live_only`
- `paper_extend`
- `rejected`

## Output Files

Validation runner creates:

- `data/feedback/daily_strategy_feedback_report.md`
- `data/feedback/telegram_feedback_dry_run.json`
- `data/feedback/strategy_version_registry.json`
- `STEP177_V5_BUILD_VALIDATION.json`

## Validation

```bash
python -m pytest -q
# 113 passed

python run_step177_v5_strategy_feedback_validation.py
# STEP177_V5_STRATEGY_FEEDBACK_VALIDATION_OK
```

## Safety Boundary

Step177 does not enable live trading.

- No live order execution
- No automatic strategy update
- Telegram feedback remains dry-run
- Promotion decisions are advisory until explicitly approved by the operator
