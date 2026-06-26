from __future__ import annotations

from pathlib import Path

from src.crypto_ai_system.package_audit import (
    assert_release_profile_is_safe,
    build_all_package_profiles,
    build_all_runtime_pruning_manifests,
    build_package_profile_manifest,
    build_runtime_pruning_manifest,
)


def project_root() -> Path:
    return Path(__file__).resolve().parents[1]


def test_step190_release_profile_excludes_tests_reports_and_runtime_artifacts() -> None:
    root = project_root()
    assert_release_profile_is_safe(root)
    manifest = build_package_profile_manifest(root, "release")
    included = set(manifest.included_files)
    assert any(p.startswith("src/crypto_ai_system/") for p in included)
    assert "README.md" in included
    assert ".env.example" in included
    assert not any(p.startswith("tests/") for p in included)
    assert not any(p.startswith("storage/latest/") for p in included)
    assert not any(p.startswith("data/reports/") for p in included)
    assert not any(p.endswith("_REPORT.md") and p.startswith("STEP") for p in included)
    assert not any(p.endswith("_BUILD_VALIDATION.json") and p.startswith("STEP") for p in included)


def test_step190_developer_and_audit_profiles_preserve_evidence() -> None:
    profiles = build_all_package_profiles(project_root())
    developer = profiles["developer"]
    audit = profiles["audit"]
    release = profiles["release"]
    assert developer["included_count"] > release["included_count"]
    assert audit["included_count"] >= release["included_count"]
    assert any(p.startswith("tests/") for p in developer["included_files"])
    assert any(p.endswith("_REPORT.md") for p in audit["included_files"])


def test_step190_runtime_pruning_manifest_is_dry_run_and_profile_specific() -> None:
    root = project_root()
    release = build_runtime_pruning_manifest(root, "release")
    developer = build_runtime_pruning_manifest(root, "developer")
    assert release.destructive_action_performed is False
    assert developer.destructive_action_performed is False
    assert release.artifact_count == developer.artifact_count
    if release.artifact_count > 0:
        assert release.decisions[0]["action"] == "prune_from_release_package"
        assert developer.decisions[0]["action"] == "keep_in_developer_package"


def test_step190_all_profiles_build_without_destructive_actions() -> None:
    profiles = build_all_package_profiles(project_root())
    pruning = build_all_runtime_pruning_manifests(project_root())
    assert set(profiles) == {"developer", "release", "audit"}
    assert set(pruning) == {"developer", "release", "audit"}
    for payload in profiles.values():
        assert payload["live_order_executed"] is False
        assert payload["real_adapter_call_performed"] is False
        assert payload["telegram_real_send"] is False
    for payload in pruning.values():
        assert payload["destructive_action_performed"] is False
