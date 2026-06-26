## Step211 v5 Paper Execution Dry-Run Bridge

Step211 consumes Step210 paper signal replay evidence and creates dry-run Paper OrderIntent artifacts.

It validates order-intent schema, idempotency keys, and candidate-level dry-run summaries without submitting any paper order or calling any adapter.

Generated outputs:

- `data/reports/step211_paper_execution_dry_run_intents.json`
- `data/reports/step211_paper_execution_dry_run_summary.json`
- `data/reports/step211_paper_execution_dry_run_summary.csv`
- `data/reports/step211_paper_execution_dry_run_report.md`
- `storage/latest/step211_paper_execution_dry_run_bridge_latest.json`

Safety boundary:

- no paper order submission
- no adapter routing
- no shadow execution
- no order lifecycle simulation
- no live order execution
- no real adapter calls
- no Telegram real send
- no external API calls
- no automatic strategy promotion
- no production cutover

Run:

```bash
PYTHONPATH=src python run_step211_v5_paper_execution_dry_run_bridge.py
PYTHONPATH=src python -m pytest -q tests/test_step211_v5_paper_execution_dry_run_bridge.py
```

PowerShell:

```powershell
$env:PYTHONPATH="src"
python run_step211_v5_paper_execution_dry_run_bridge.py
python -m pytest -q tests/test_step211_v5_paper_execution_dry_run_bridge.py
```
