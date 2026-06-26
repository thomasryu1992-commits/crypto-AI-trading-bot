from __future__ import annotations

import shutil
from pathlib import Path
from typing import Dict, List

from .package_inventory import find_safe_cleanup_candidates


def remove_safe_cleanup_candidates(root: str | Path, *, dry_run: bool = True) -> Dict[str, object]:
    root_path = Path(root).resolve()
    candidates = find_safe_cleanup_candidates(root_path)
    removed: List[str] = []
    for rel in candidates:
        path = root_path / rel
        if dry_run:
            continue
        if path.is_dir():
            shutil.rmtree(path)
        elif path.exists():
            path.unlink()
        removed.append(rel)
    return {
        "dry_run": dry_run,
        "candidate_count": len(candidates),
        "candidates": candidates,
        "removed": removed,
        "policy": "safe_cache_only",
    }
