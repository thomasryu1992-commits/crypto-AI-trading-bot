from __future__ import annotations

from pathlib import Path
from typing import Dict

from crypto_ai_system.config import AppConfig


def ensure_storage_dirs(cfg: AppConfig) -> Dict[str, Path]:
    keys = {
        'root': cfg.get('storage.root_dir', 'storage'),
        'latest': cfg.get('storage.latest_dir', 'storage/latest'),
        'backup': cfg.get('storage.backup_dir', 'storage/backup/spreadsheet'),
        'spreadsheet_backup': cfg.get('storage.backup_dir', 'storage/backup/spreadsheet'),
        'queue': cfg.get('storage.queue_dir', 'storage/queue'),
        'logs': cfg.get('storage.log_dir', 'storage/logs'),
        'backtest': cfg.get('storage.backtest_dir', 'storage/backtest'),
        'raw': cfg.get('storage.raw_dir', 'storage/raw'),
        'features': cfg.get('storage.features_dir', 'storage/features'),
        'signals': cfg.get('storage.signals_dir', 'storage/signals'),
        'orders': cfg.get('storage.orders_dir', 'storage/orders'),
    }
    paths = {k: (cfg.root / v).resolve() for k, v in keys.items()}
    for p in paths.values():
        p.mkdir(parents=True, exist_ok=True)
    return paths
