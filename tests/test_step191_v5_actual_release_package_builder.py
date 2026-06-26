from __future__ import annotations

import zipfile
from pathlib import Path

from src.crypto_ai_system.package_audit.release_package_builder import build_profile_zip, inspect_release_zip


def test_release_package_builder_creates_policy_safe_zip(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    out = tmp_path / "release.zip"
    result = build_profile_zip(root, out, profile="release", release_root_dir="release_test")
    assert out.exists()
    assert result.status == "STEP191_RELEASE_PACKAGE_BUILD_OK"
    assert result.excluded_tests is True
    assert result.excluded_runtime_artifacts is True
    assert result.excluded_step_reports is True
    assert result.live_order_executed is False
    assert result.real_adapter_call_performed is False


def test_release_zip_excludes_tests_reports_and_runtime_artifacts(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    out = tmp_path / "release.zip"
    build_profile_zip(root, out, profile="release", release_root_dir="release_test")
    inspection = inspect_release_zip(out)
    assert inspection["excluded_tests"] is True
    assert inspection["excluded_runtime_artifacts"] is True
    assert inspection["excluded_step_reports"] is True
    with zipfile.ZipFile(out, "r") as zf:
        names = zf.namelist()
    assert any(name.endswith("README.md") for name in names)
    assert any("src/crypto_ai_system/" in name for name in names)
    assert not any("/tests/" in name for name in names)
    assert not any(name.endswith("_BUILD_VALIDATION.json") for name in names)
