## Step210 v5 Paper Signal Replay

Step210 consumes the Step209 paper observation queue and replays eligible observation candidates on local BTC price CSV data.

It produces replay evidence only:

- `data/reports/step210_paper_signal_replay_events.json`
- `data/reports/step210_paper_signal_replay_summary.json`
- `data/reports/step210_paper_signal_replay_summary.csv`
- `data/reports/step210_paper_signal_replay_report.md`
- `storage/latest/step210_paper_signal_replay_latest.json`

Safety boundary:

- no paper order execution
- no live order execution
- no real adapter calls
- no Telegram real send
- no external API calls
- no automatic strategy promotion
- no production cutover

Run:

```bash
PYTHONPATH=src python run_step210_v5_paper_signal_replay.py
PYTHONPATH=src python -m pytest -q tests/test_step210_v5_paper_signal_replay.py
```

PowerShell:

```powershell
$env:PYTHONPATH="src"
python run_step210_v5_paper_signal_replay.py
python -m pytest -q tests/test_step210_v5_paper_signal_replay.py
```
