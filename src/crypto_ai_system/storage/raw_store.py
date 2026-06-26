from __future__ import annotations

from pathlib import Path
from typing import Dict

import pandas as pd

from crypto_ai_system.config import AppConfig
from crypto_ai_system.storage.paths import ensure_storage_dirs


def _append_dedup(df: pd.DataFrame, path: Path) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    incoming = df.copy()
    if path.exists():
        try:
            existing = pd.read_csv(path)
            combined = pd.concat([existing, incoming], ignore_index=True)
        except Exception:
            combined = incoming
    else:
        combined = incoming

    dedup_keys = [c for c in ['timestamp', 'symbol', 'exchange_market', 'timeframe', 'source'] if c in combined.columns]
    if dedup_keys:
        combined = combined.drop_duplicates(subset=dedup_keys, keep='last')
    elif 'timestamp' in combined.columns:
        combined = combined.drop_duplicates(subset=['timestamp'], keep='last')
    if 'timestamp' in combined.columns:
        combined = combined.sort_values('timestamp')
    combined.to_csv(path, index=False)
    return str(path)


def store_raw_bundle(cfg: AppConfig, bundle: Dict[str, pd.DataFrame]) -> Dict[str, str]:
    paths = ensure_storage_dirs(cfg)
    raw_dir = paths['raw'] / 'extended'
    raw_dir.mkdir(parents=True, exist_ok=True)
    written: Dict[str, str] = {}
    for name, df in bundle.items():
        if isinstance(df, pd.DataFrame):
            written[name] = _append_dedup(df, raw_dir / f'{name}.csv')
    return written
