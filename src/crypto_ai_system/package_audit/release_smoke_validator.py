from __future__ import annotations

import hashlib
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import zipfile
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Sequence


REQUIRED_RELEASE_FILES = [
    "README.md",
    ".env.example",
    "requirements.txt",
    "config/settings.yaml",
    "config/operator_allowlist.example.json",
    "src/crypto_ai_system/__init__.py",
    "src/crypto_ai_system/ops/v5_daily_operation.py",
    "src/crypto_ai_system/safety/safety_boundary_regression.py",
    "run_step179_v5_daily_operation.py",
    "run_step188_v5_safety_boundary_regression.py",
    "run_step193_v5_runtime_config_validation.py",
]

FORBIDDEN_RELEASE_PREFIXES = [
    "tests/",
    "storage/latest/",
    "storage/logs/",
    "data/events/",
    "data/reports/",
    "data/telegram/",
    "data/feedback/",
    "data/stores/",
    ".pytest_cache/",
]

FORBIDDEN_RELEASE_SUFFIXES = [
    ".pyc",
]

REQUIRED_IMPORTS = [
    "src.crypto_ai_system.safety.safety_boundary_regression",
    "src.crypto_ai_system.ops.v5_daily_operation",
    "src.crypto_ai_system.package_audit.release_package_builder",
    "src.crypto_ai_system.package_audit.runtime_config_validator",
    "src.crypto_ai_system.package_audit.production_cutover_preflight",
]

DEFAULT_SMOKE_RUNNERS = [
    "run_step188_v5_safety_boundary_regression.py",
    "run_step179_v5_daily_operation.py",
    "run_step193_v5_runtime_config_validation.py",
]


@dataclass
class RunnerSmokeResult:
    runner: str
    returncode: int
    stdout_tail: str
    stderr_tail: str
    passed: bool

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


@dataclass
class ReleaseSmokeValidationResult:
    status: str
    release_zip: str
    extract_root: str
    release_root: str
    zip_file_count: int
    zip_size_bytes: int
    sha256: str
    required_files_present: bool
    forbidden_files_absent: bool
    imports_ok: bool
    smoke_runners_ok: bool
    smoke_runner_results: List[Dict[str, object]]
    missing_required_files: List[str]
    forbidden_files_found: List[str]
    import_failures: List[str]
    live_order_executed: bool = False
    real_adapter_call_performed: bool = False
    telegram_real_send: bool = False
    auto_live_apply: bool = False
    destructive_action_performed: bool = False

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _strip_root(namelist: Sequence[str]) -> tuple[str, list[str]]:
    files = [n for n in namelist if not n.endswith("/")]
    if not files:
        return "", []
    roots = {Path(n).parts[0] for n in files if Path(n).parts}
    root = sorted(roots)[0] if len(roots) == 1 else ""
    stripped: list[str] = []
    for name in files:
        parts = Path(name).parts
        if root and parts and parts[0] == root:
            stripped.append("/".join(parts[1:]))
        else:
            stripped.append(name)
    return root, stripped


def inspect_release_zip_contents(zip_path: str | Path) -> Dict[str, object]:
    path = Path(zip_path).resolve()
    with zipfile.ZipFile(path, "r") as zf:
        root_dir, stripped = _strip_root(zf.namelist())
    missing = [p for p in REQUIRED_RELEASE_FILES if p not in stripped]
    forbidden = []
    for rel in stripped:
        if any(rel.startswith(prefix) for prefix in FORBIDDEN_RELEASE_PREFIXES):
            forbidden.append(rel)
        if "/" not in rel and Path(rel).name.startswith("test_"):
            forbidden.append(rel)
        if rel == "config/operator_allowlist.json":
            forbidden.append(rel)
        if "__pycache__/" in rel or any(rel.endswith(suffix) for suffix in FORBIDDEN_RELEASE_SUFFIXES):
            forbidden.append(rel)
        name = Path(rel).name
        if name.startswith("STEP") and (name.endswith("_REPORT.md") or name.endswith("_BUILD_VALIDATION.json")):
            forbidden.append(rel)
    return {
        "release_zip": path.as_posix(),
        "root_dir": root_dir,
        "zip_file_count": len(stripped),
        "zip_size_bytes": path.stat().st_size,
        "sha256": _sha256_file(path),
        "missing_required_files": sorted(set(missing)),
        "forbidden_files_found": sorted(set(forbidden)),
        "required_files_present": len(missing) == 0,
        "forbidden_files_absent": len(forbidden) == 0,
    }


def _find_release_root(extract_root: Path, expected_root_dir: str | None = None) -> Path:
    if expected_root_dir and (extract_root / expected_root_dir).is_dir():
        return extract_root / expected_root_dir
    dirs = [p for p in extract_root.iterdir() if p.is_dir()]
    if len(dirs) == 1:
        return dirs[0]
    if (extract_root / "src").is_dir():
        return extract_root
    raise AssertionError(f"Could not determine release root under {extract_root}")


def _check_imports(release_root: Path) -> List[str]:
    failures: list[str] = []
    sys.path.insert(0, str(release_root))
    sys.path.insert(0, str(release_root / "src"))
    try:
        for module_name in REQUIRED_IMPORTS:
            try:
                __import__(module_name)
            except Exception as exc:  # pragma: no cover - diagnostic payload
                failures.append(f"{module_name}: {type(exc).__name__}: {exc}")
    finally:
        try:
            sys.path.remove(str(release_root))
        except ValueError:
            pass
        try:
            sys.path.remove(str(release_root / "src"))
        except ValueError:
            pass
    return failures


def _run_smoke_runner(release_root: Path, runner: str, timeout_sec: int) -> RunnerSmokeResult:
    script = release_root / runner
    if not script.exists():
        return RunnerSmokeResult(
            runner=runner,
            returncode=127,
            stdout_tail="",
            stderr_tail=f"missing runner: {runner}",
            passed=False,
        )
    env = {
        **dict(),
    }
    # Keep the caller environment but make release imports deterministic.
    import os
    env = os.environ.copy()
    env["PYTHONPATH"] = f"{release_root}:{release_root / 'src'}"
    env.setdefault("LIVE_TRADING_ENABLED", "false")
    env.setdefault("ENABLE_LIVE_ADAPTERS", "false")
    env.setdefault("TELEGRAM_DELIVERY_MODE", "dry_run")
    completed = subprocess.run(
        [sys.executable, script.name],
        cwd=release_root,
        env=env,
        text=True,
        capture_output=True,
        timeout=timeout_sec,
    )
    stdout = completed.stdout[-2000:]
    stderr = completed.stderr[-2000:]
    safety_text = f"{stdout}\n{stderr}"
    unsafe_markers = [
        "live_order_executed: True",
        "telegram_real_send: True",
        "auto_live_apply: True",
    ]
    passed = completed.returncode == 0 and not any(marker in safety_text for marker in unsafe_markers)
    return RunnerSmokeResult(
        runner=runner,
        returncode=completed.returncode,
        stdout_tail=stdout,
        stderr_tail=stderr,
        passed=passed,
    )


def validate_release_package_install(
    release_zip: str | Path,
    *,
    extract_parent: str | Path | None = None,
    expected_root_dir: str | None = "crypto_ai_system_v5_release",
    smoke_runners: Sequence[str] = DEFAULT_SMOKE_RUNNERS,
    runner_timeout_sec: int = 45,
    cleanup_extract: bool = False,
) -> ReleaseSmokeValidationResult:
    """Extract and smoke-test the release package as a standalone install.

    The validator is intentionally non-destructive. It extracts the release ZIP into a
    temporary or provided folder, checks release packaging policy, imports key modules,
    and runs selected dry-run runners. It never enables live trading, adapters, Telegram
    sends, or auto strategy promotion.
    """
    zip_path = Path(release_zip).resolve()
    if extract_parent is None:
        extract_dir = Path(tempfile.mkdtemp(prefix="crypto_ai_release_smoke_"))
        created_temp = True
    else:
        extract_dir = Path(extract_parent).resolve()
        if extract_dir.exists():
            shutil.rmtree(extract_dir)
        extract_dir.mkdir(parents=True, exist_ok=True)
        created_temp = False

    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(extract_dir)
        release_root = _find_release_root(extract_dir, expected_root_dir)
        inspection = inspect_release_zip_contents(zip_path)
        import_failures = _check_imports(release_root)
        runner_results = [_run_smoke_runner(release_root, runner, runner_timeout_sec) for runner in smoke_runners]
        smoke_ok = all(r.passed for r in runner_results)
        status = "STEP192_RELEASE_SMOKE_INSTALL_VALIDATION_OK" if (
            inspection["required_files_present"]
            and inspection["forbidden_files_absent"]
            and not import_failures
            and smoke_ok
        ) else "STEP192_RELEASE_SMOKE_INSTALL_VALIDATION_FAILED"
        return ReleaseSmokeValidationResult(
            status=status,
            release_zip=zip_path.as_posix(),
            extract_root=extract_dir.as_posix(),
            release_root=release_root.as_posix(),
            zip_file_count=int(inspection["zip_file_count"]),
            zip_size_bytes=int(inspection["zip_size_bytes"]),
            sha256=str(inspection["sha256"]),
            required_files_present=bool(inspection["required_files_present"]),
            forbidden_files_absent=bool(inspection["forbidden_files_absent"]),
            imports_ok=not import_failures,
            smoke_runners_ok=smoke_ok,
            smoke_runner_results=[r.to_dict() for r in runner_results],
            missing_required_files=list(inspection["missing_required_files"]),
            forbidden_files_found=list(inspection["forbidden_files_found"]),
            import_failures=import_failures,
        )
    finally:
        if cleanup_extract and (created_temp or extract_parent is not None):
            shutil.rmtree(extract_dir, ignore_errors=True)


def write_release_smoke_result(root: str | Path, result: ReleaseSmokeValidationResult) -> Dict[str, object]:
    root_path = Path(root).resolve()
    payload = {
        **result.to_dict(),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    for rel in [
        "storage/latest/step192_release_smoke_validation_result.json",
        "data/reports/step192_release_smoke_validation_result.json",
        "STEP192_V5_BUILD_VALIDATION.json",
    ]:
        path = root_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return payload
