from __future__ import annotations

import shutil
import zipfile
from pathlib import Path

from src.crypto_ai_system.package_audit import build_profile_zip, validate_secrets_policy
from src.crypto_ai_system.package_audit.secrets_policy import (
    inspect_release_zip_for_secrets,
    validate_gitignore_secret_policy,
    validate_local_override_example,
)


def test_step194_gitignore_and_local_override_policy_are_safe() -> None:
    root = Path(__file__).resolve().parents[1]
    gitignore_safe, gitignore_findings = validate_gitignore_secret_policy(root)
    assert gitignore_safe, [f.to_dict() for f in gitignore_findings]
    override_safe, override_findings = validate_local_override_example(root)
    assert override_safe, [f.to_dict() for f in override_findings]


def test_step194_release_package_excludes_secrets_and_local_overrides(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    release_zip = tmp_path / "release.zip"
    build = build_profile_zip(root, release_zip, profile="release", release_root_dir="crypto_ai_system_v5_release")
    assert build.status == "STEP191_RELEASE_PACKAGE_BUILD_OK"
    local_only, forbidden = inspect_release_zip_for_secrets(release_zip)
    assert local_only == []
    assert forbidden == []
    with zipfile.ZipFile(release_zip, "r") as zf:
        names = zf.namelist()
    assert not any("config/operator_allowlist.json" in name for name in names)
    assert not any("config/local_overrides.yaml" in name for name in names)
    assert not any("secrets/" in name for name in names)


def test_step194_secrets_policy_validator_passes_clean_tree(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    release_zip = tmp_path / "release.zip"
    build_profile_zip(root, release_zip, profile="release", release_root_dir="crypto_ai_system_v5_release")
    result = validate_secrets_policy(root, release_zip=release_zip)
    assert result.status == "STEP194_SECRETS_POLICY_VALIDATION_OK", result.findings
    assert result.gitignore_safe is True
    assert result.env_example_safe is True
    assert result.local_override_policy_safe is True
    assert result.release_zip_safe is True
    assert result.leaked_secret_count == 0
    assert result.live_order_executed is False
    assert result.telegram_real_send is False


def test_step194_detects_real_secret_in_env_example(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    dst = tmp_path / "pkg"
    shutil.copytree(root, dst, ignore=shutil.ignore_patterns(".pytest_cache", "__pycache__", "*.pyc", "dist"))
    env_path = dst / ".env.example"
    env_path.write_text(env_path.read_text(encoding="utf-8") + "\nCOINALYZE_API_KEY=sk-real-secret-token-1234567890\n", encoding="utf-8")
    result = validate_secrets_policy(dst)
    assert result.status == "STEP194_SECRETS_POLICY_VALIDATION_FAILED"
    assert result.leaked_secret_count >= 1
    assert any(f["path"] == ".env.example" for f in result.findings)


def test_step194_detects_secret_file_leak_in_release_zip(tmp_path: Path) -> None:
    leak_zip = tmp_path / "leak.zip"
    with zipfile.ZipFile(leak_zip, "w") as zf:
        zf.writestr("crypto_ai_system_v5_release/secrets/telegram_bot_token.txt", "123456789:ABCDEF_REAL_TOKEN_VALUE_123456789")
    local_only, forbidden = inspect_release_zip_for_secrets(leak_zip)
    assert "secrets/telegram_bot_token.txt" in local_only
    assert "secrets/telegram_bot_token.txt" in forbidden
