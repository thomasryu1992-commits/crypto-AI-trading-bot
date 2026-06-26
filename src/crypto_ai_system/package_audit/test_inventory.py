from __future__ import annotations

from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Dict, List


@dataclass
class PackageTestInventory:
    total_tests: int
    step_tests: Dict[str, List[str]]
    legacy_root_tests: List[str]
    latest_v5_tests: List[str]
    notes: List[str]

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


def build_test_inventory(root: str | Path) -> PackageTestInventory:
    root_path = Path(root).resolve()
    test_dir = root_path / "tests"
    test_files = sorted(p for p in test_dir.glob("test_*.py")) if test_dir.exists() else []
    step_tests: Dict[str, List[str]] = {}
    latest_v5_tests: List[str] = []
    for p in test_files:
        parts = p.stem.split("_")
        step = next((part for part in parts if part.startswith("step")), "general")
        step_tests.setdefault(step, []).append(p.name)
        if "v5" in p.stem or any(part in p.stem for part in ["step172", "step173", "step174", "step175", "step176", "step177", "step178", "step179", "step180", "step181", "step182", "step183", "step184", "step185", "step186", "step187", "step188"]):
            latest_v5_tests.append(p.name)

    legacy_root_tests = sorted(p.name for p in root_path.glob("test_*.py"))
    notes = [
        "Root-level test_*.py files are preserved as legacy smoke tests.",
        "Canonical regression tests are under tests/.",
        "Step189 does not delete older tests because many are safety regression anchors.",
    ]
    return PackageTestInventory(
        total_tests=len(test_files) + len(legacy_root_tests),
        step_tests={k: sorted(v) for k, v in sorted(step_tests.items())},
        legacy_root_tests=legacy_root_tests,
        latest_v5_tests=sorted(latest_v5_tests),
        notes=notes,
    )
