from __future__ import annotations

import zipfile
from pathlib import Path

from src.crypto_ai_system.package_audit import (
    build_profile_zip,
    inspect_release_zip_contents,
    validate_release_package_install,
)


def test_release_zip_content_policy(tmp_path: Path) -> None:
    root = Path.cwd()
    release_zip = tmp_path / "release.zip"
    build_profile_zip(root, release_zip, profile="release", release_root_dir="crypto_ai_system_v5_release")
    inspection = inspect_release_zip_contents(release_zip)
    assert inspection["required_files_present"] is True
    assert inspection["forbidden_files_absent"] is True
    assert inspection["zip_file_count"] > 100


def test_release_package_smoke_install_runs_safety_runner(tmp_path: Path) -> None:
    root = Path.cwd()
    release_zip = tmp_path / "release.zip"
    build_profile_zip(root, release_zip, profile="release", release_root_dir="crypto_ai_system_v5_release")
    result = validate_release_package_install(
        release_zip,
        extract_parent=tmp_path / "install",
        smoke_runners=["run_step188_v5_safety_boundary_regression.py"],
        cleanup_extract=False,
    )
    assert result.status == "STEP192_RELEASE_SMOKE_INSTALL_VALIDATION_OK"
    assert result.required_files_present is True
    assert result.forbidden_files_absent is True
    assert result.imports_ok is True
    assert result.smoke_runners_ok is True
    assert result.live_order_executed is False
    assert result.telegram_real_send is False


def test_release_zip_excludes_tests_reports_and_runtime_outputs(tmp_path: Path) -> None:
    root = Path.cwd()
    release_zip = tmp_path / "release.zip"
    build_profile_zip(root, release_zip, profile="release", release_root_dir="crypto_ai_system_v5_release")
    with zipfile.ZipFile(release_zip, "r") as zf:
        names = zf.namelist()
    assert not any("/tests/" in n for n in names)
    assert not any(n.endswith("_REPORT.md") and "/STEP" in n for n in names)
    assert not any("/storage/latest/" in n for n in names)
    assert not any("__pycache__/" in n or n.endswith(".pyc") for n in names)
