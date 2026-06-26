# Codex Task: Implement Step209 v5 Paper Observation Queue

Repository: `thomasryu1992-commits/crypto-AI-trading-bot`
Base branch: `main`

## Context
The repo currently ends at Step208. Step208 registers Step207 expanded OOS review/watchlist candidates into a paper-trading candidate registry. It explicitly does not execute paper orders, promote strategies, call external APIs, call live adapters, send Telegram, or enable live trading.

## Goal
Implement Step209 as a safe bridge from the Step208 candidate registry to a track-only paper observation queue.

Step209 must:
1. Read or generate `storage/latest/step208_paper_trading_candidate_registry_latest.json`.
2. Convert each Step208 candidate into a paper observation queue item.
3. Enable only signal observation metadata.
4. Keep paper order execution disabled.
5. Keep live trading, live adapter calls, Telegram real sends, external API calls, and auto-promotion disabled.
6. Require operator review for every queue item.
7. Write JSON, CSV, Markdown, and latest-result artifacts.
8. Add validation and tests.

## Apply this patch
Use the attached `step209_patch.diff`:

```bash
git apply step209_patch.diff
PYTHONPATH=src python run_step209_v5_paper_observation_queue.py
PYTHONPATH=src pytest -q tests/test_step209_v5_paper_observation_queue.py
```

## Expected runner output
```text
STEP209_V5_PAPER_OBSERVATION_QUEUE_OK
queue_item_count: >0
paper_observation_queue_created: True
paper_signal_observation_enabled: True
paper_order_execution_enabled: False
paper_trade_execution_enabled: False
source_policy_enforced: True
operator_review_required: True
auto_strategy_promotion: False
external_api_call_performed: False
live_order_executed: False
telegram_real_send: False
```

## Safety boundary
Step209 is not a live trading step. It does not place paper orders or live orders. It creates only observation queue artifacts for future paper/live-readiness evaluation.
