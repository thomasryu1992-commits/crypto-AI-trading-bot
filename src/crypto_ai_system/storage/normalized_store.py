from __future__ import annotations

from pathlib import Path
from typing import Dict

import pandas as pd

from crypto_ai_system.config import AppConfig
from crypto_ai_system.storage.paths import ensure_storage_dirs


def _append_dedup_csv(path: Path, df: pd.DataFrame, keys: list[str] | None = None) -> str:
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

    dedup_keys = keys or [c for c in ['timestamp', 'symbol', 'exchange_market', 'timeframe', 'source'] if c in combined.columns]
    if dedup_keys:
        combined = combined.drop_duplicates(subset=dedup_keys, keep='last')
    if 'timestamp' in combined.columns:
        combined = combined.sort_values('timestamp')
    combined.to_csv(path, index=False)
    return str(path)


def store_normalized_frames(cfg: AppConfig, frames: Dict[str, pd.DataFrame]) -> Dict[str, str]:
    paths = ensure_storage_dirs(cfg)
    normalized_dir = paths['root'] / 'normalized'
    written: Dict[str, str] = {}
    for name, df in frames.items():
        if isinstance(df, pd.DataFrame) and not df.empty:
            written[name] = _append_dedup_csv(normalized_dir / f'{name}.csv', df)
    return written
