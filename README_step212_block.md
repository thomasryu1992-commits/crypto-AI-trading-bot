## Step212 v5 Simulated Paper Order Lifecycle

Step212 consumes Step211 dry-run Paper OrderIntent artifacts and creates local simulated lifecycle events.

Lifecycle sequence:

```text
SIMULATED_SUBMIT
→ SIMULATED_ACK
→ SIMULATED_FILL
→ SIMULATED_CLOSE
```

Generated outputs:

- `data/reports/step212_simulated_paper_order_lifecycle_events.json`
- `data/events/step212_simulated_paper_order_lifecycle_events.jsonl`
- `data/reports/step212_simulated_paper_order_lifecycle_summary.json`
- `data/reports/step212_simulated_paper_order_lifecycle_summary.csv`
- `data/reports/step212_simulated_paper_order_lifecycle_report.md`
- `storage/latest/step212_simulated_paper_order_lifecycle_latest.json`

Safety boundary:

- local lifecycle simulation only
- no paper order submission
- no adapter routing
- no ShadowExecutionEngine call
- no live order execution
- no real adapter calls
- no Telegram real send
- no external API calls
- no automatic strategy promotion
- no production cutover

Run:

```bash
PYTHONPATH=src python run_step212_v5_simulated_paper_order_lifecycle.py
PYTHONPATH=src python -m pytest -q tests/test_step212_v5_simulated_paper_order_lifecycle.py
```

PowerShell:

```powershell
$env:PYTHONPATH="src"
python run_step212_v5_simulated_paper_order_lifecycle.py
python -m pytest -q tests/test_step212_v5_simulated_paper_order_lifecycle.py
```
