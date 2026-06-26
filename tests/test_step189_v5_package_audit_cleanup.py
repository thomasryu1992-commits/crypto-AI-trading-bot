from __future__ import annotations

from pathlib import Path

from src.crypto_ai_system.package_audit import (
    assert_package_preserves_required_paths,
    build_package_inventory,
    build_test_inventory,
    remove_safe_cleanup_candidates,
)


def project_root() -> Path:
    return Path(__file__).resolve().parents[1]


def test_step189_package_preserves_required_paths() -> None:
    root = project_root()
    assert_package_preserves_required_paths(root)
    inventory = build_package_inventory(root)
    assert inventory.protected_dirs_present["src/crypto_ai_system"] is True
    assert inventory.protected_dirs_present["tests"] is True
    assert inventory.protected_dirs_present["execution"] is True
    assert inventory.total_runner_files >= 20
    assert inventory.total_test_files >= 20


def test_step189_test_inventory_keeps_latest_v5_regression_tests() -> None:
    tests = build_test_inventory(project_root())
    assert tests.total_tests >= 20
    assert "test_step188_v5_safety_boundary_regression.py" in tests.latest_v5_tests
    assert any(name.startswith("test_step177") for name in tests.latest_v5_tests)
    assert tests.legacy_root_tests  # preserved, not deleted


def test_step189_cleanup_policy_is_cache_only_dry_run() -> None:
    result = remove_safe_cleanup_candidates(project_root(), dry_run=True)
    assert result["policy"] == "safe_cache_only"
    assert result["dry_run"] is True
    assert "removed" in result
