## Step213 v5 Paper Lifecycle Outcome Store

Step213 consumes Step212 simulated paper order lifecycle summaries and normalizes them into paper lifecycle outcome evidence records.

Generated outputs:

- `data/reports/step213_paper_lifecycle_outcome_records.json`
- `data/stores/step213_paper_lifecycle_outcomes.jsonl`
- `data/reports/step213_paper_lifecycle_outcome_candidate_aggregates.json`
- `data/reports/step213_paper_lifecycle_outcome_candidate_aggregates.csv`
- `data/reports/step213_paper_lifecycle_outcome_store_report.md`
- `storage/latest/step213_paper_lifecycle_outcome_store_latest.json`

Purpose:

- create feedback-engine-readable paper outcome evidence
- aggregate outcomes by paper observation candidate
- classify candidates as review-only / watchlist / blocked
- keep strategy promotion disabled

Safety boundary:

- no paper order execution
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
PYTHONPATH=src python run_step213_v5_paper_lifecycle_outcome_store.py
PYTHONPATH=src python -m pytest -q tests/test_step213_v5_paper_lifecycle_outcome_store.py
```

PowerShell:

```powershell
$env:PYTHONPATH="src"
python run_step213_v5_paper_lifecycle_outcome_store.py
python -m pytest -q tests/test_step213_v5_paper_lifecycle_outcome_store.py
```
