from __future__ import annotations

from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Dict, Iterable, List


PROTECTED_FUNCTIONAL_DIRS = [
    "src/crypto_ai_system",
    "tests",
    "config",
    "data",
    "storage",
    "execution",
    "runtime",
    "events",
    "workers",
    "auth",
    "stores",
    "feedback",
    "ops",
    "operator_commands",
    "web",
    "venue",
    "safety",
]

LEGACY_COMPAT_WRAPPER_DIRS = [
    "analysis",
    "bridge",
    "builders",
    "collectors",
    "core",
    "data_collector_bot",
    "data_health",
    "execution",
    "feedback",
    "forward_test",
    "integrations",
    "knowledge_base",
    "knowledge_engine",
    "notify",
    "operator_commands",
    "ops",
    "reports",
    "research",
    "research_bot",
    "risk",
    "runtime",
    "safety",
    "scheduler",
    "storage_layer",
    "stores",
    "system_guard",
    "testnet",
    "trading",
    "trading_bot",
    "venue",
    "web",
    "workers",
]

SAFE_REMOVE_PATTERNS = [
    "__pycache__",
    ".pytest_cache",
    "*.pyc",
    ".DS_Store",
]

RUNTIME_ARTIFACT_DIRS = [
    "data/events",
    "data/reports",
    "data/telegram",
    "data/feedback",
    "data/stores",
    "storage/latest",
    "storage/logs",
]


@dataclass
class PackageInventory:
    root: str
    total_files: int
    total_python_files: int
    total_test_files: int
    total_runner_files: int
    protected_dirs_present: Dict[str, bool]
    wrapper_dirs_present: Dict[str, bool]
    safe_cleanup_candidates: List[str]
    runtime_artifact_candidates: List[str]
    step_report_files: List[str]
    validation_json_files: List[str]
    notes: List[str]

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


def _relative(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()


def _matches_suffix(path: Path, suffix: str) -> bool:
    return path.name == suffix or path.match(suffix)


def find_safe_cleanup_candidates(root: Path) -> List[str]:
    candidates: List[str] = []
    for path in root.rglob("*"):
        if path.name in {"__pycache__", ".pytest_cache", ".DS_Store"}:
            candidates.append(_relative(path, root))
        elif path.is_file() and path.suffix == ".pyc":
            candidates.append(_relative(path, root))
    return sorted(set(candidates))


def find_runtime_artifact_candidates(root: Path) -> List[str]:
    candidates: List[str] = []
    for rel_dir in RUNTIME_ARTIFACT_DIRS:
        d = root / rel_dir
        if not d.exists():
            continue
        for path in d.rglob("*"):
            if path.is_file() and path.suffix in {".json", ".jsonl", ".md", ".txt", ".csv"}:
                candidates.append(_relative(path, root))
    return sorted(set(candidates))


def build_package_inventory(root: str | Path) -> PackageInventory:
    root_path = Path(root).resolve()
    files = [p for p in root_path.rglob("*") if p.is_file()]
    python_files = [p for p in files if p.suffix == ".py"]
    test_files = [p for p in files if p.name.startswith("test_") and p.suffix == ".py"]
    runner_files = [p for p in files if p.name.startswith("run_") and p.suffix == ".py"]
    protected = {d: (root_path / d).exists() for d in PROTECTED_FUNCTIONAL_DIRS}
    wrappers = {d: (root_path / d).exists() for d in LEGACY_COMPAT_WRAPPER_DIRS}
    step_reports = sorted(p.name for p in root_path.glob("STEP*_REPORT.md"))
    validation_json = sorted(p.name for p in root_path.glob("STEP*_BUILD_VALIDATION.json"))

    notes = [
        "Step189 is audit-first and preserve-first.",
        "Do not remove functional modules, wrappers, tests, docs, or sample storage fixtures automatically.",
        "Safe cleanup is limited to caches, pyc files, and OS metadata.",
        "Runtime artifacts are inventoried separately; they should only be pruned by explicit packaging policy.",
    ]

    return PackageInventory(
        root=root_path.as_posix(),
        total_files=len(files),
        total_python_files=len(python_files),
        total_test_files=len(test_files),
        total_runner_files=len(runner_files),
        protected_dirs_present=protected,
        wrapper_dirs_present=wrappers,
        safe_cleanup_candidates=find_safe_cleanup_candidates(root_path),
        runtime_artifact_candidates=find_runtime_artifact_candidates(root_path),
        step_report_files=step_reports,
        validation_json_files=validation_json,
        notes=notes,
    )


def assert_package_preserves_required_paths(root: str | Path) -> None:
    inventory = build_package_inventory(root)
    missing = [path for path, present in inventory.protected_dirs_present.items() if not present]
    if missing:
        raise AssertionError(f"Missing protected paths: {missing}")
    if inventory.total_test_files < 20:
        raise AssertionError("Test inventory unexpectedly small; possible accidental cleanup.")
    if inventory.total_runner_files < 20:
        raise AssertionError("Runner inventory unexpectedly small; possible accidental cleanup.")
