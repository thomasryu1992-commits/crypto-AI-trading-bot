from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

import pandas as pd


def append_dict_to_csv(path: str | Path, row: Dict[str, Any]) -> None:
    append_df_csv(path, pd.DataFrame([row]))


def append_df_csv(path: str | Path, df: pd.DataFrame, dedup_subset: list[str] | None = None) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    incoming = df.copy()
    if p.exists():
        try:
            existing = pd.read_csv(p)
            combined = pd.concat([existing, incoming], ignore_index=True)
        except Exception:
            combined = incoming
    else:
        combined = incoming
    subset = dedup_subset or [c for c in ['timestamp', 'symbol', 'exchange_market', 'timeframe'] if c in combined.columns]
    if subset:
        combined = combined.drop_duplicates(subset=subset, keep='last')
    combined.to_csv(p, index=False)


def write_df_csv(path: str | Path, df: pd.DataFrame) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(p, index=False)
