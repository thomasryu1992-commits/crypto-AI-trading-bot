from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

from crypto_ai_system.storage.csv_backup import append_dict_to_csv
from crypto_ai_system.storage.retry_queue import enqueue_retry


class SpreadsheetWriter:
    """Spreadsheet-first writer skeleton preserved from Step150/156.

    Step157E still writes a local CSV backup first. A real Google Sheets client can
    be added behind this interface without changing the strategy/backtest layer.
    Failed writes are routed into the retry queue.
    """

    def __init__(self, backup_dir: str | Path, queue_path: str | Path):
        self.backup_dir = Path(backup_dir)
        self.queue_path = Path(queue_path)

    def write_row(self, sheet_name: str, row: Dict[str, Any]) -> None:
        try:
            append_dict_to_csv(self.backup_dir / f'{sheet_name}.csv', row)
        except Exception as exc:
            enqueue_retry(self.queue_path, {'sheet': sheet_name, 'row': row}, reason=str(exc))
            raise
