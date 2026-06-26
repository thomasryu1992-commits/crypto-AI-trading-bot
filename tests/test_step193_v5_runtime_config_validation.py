from __future__ import annotations

import json
import shutil
from pathlib import Path

from src.crypto_ai_system.package_audit import build_profile_zip, validate_runtime_config
from src.crypto_ai_system.package_audit.runtime_config_validator import (
    parse_env_template,
    validate_env_template,
    validate_operator_allowlist,
    validate_settings_yaml,
)


def test_step193_env_template_defaults_are_hardened() -> None:
    root = Path(__file__).resolve().parents[1]
    safe, required_present, issues = validate_env_template(root)
    assert safe, [i.to_dict() for i in issues]
    assert required_present
    env = parse_env_template(root / ".env.example")
    assert env["LIVE_TRADING_ENABLED"].lower() == "false"
    assert env["ENABLE_LIVE_ADAPTERS"].lower() == "false"
    assert env["TELEGRAM_DELIVERY_MODE"] == "dry_run"
    assert env["TELEGRAM_SEND_APPROVED"].lower() == "false"
    assert env["HOT_PATH_ALLOW_LIVE_EXECUTION"].lower() == "false"
    assert env["RECOVERY_AUTO_EXECUTE"].lower() == "false"


def test_step193_settings_yaml_defaults_are_hardened() -> None:
    root = Path(__file__).resolve().parents[1]
    safe, sections_present, issues = validate_settings_yaml(root)
    assert safe, [i.to_dict() for i in issues]
    assert sections_present


def test_step193_operator_allowlist_is_fail_closed() -> None:
    root = Path(__file__).resolve().parents[1]
    safe, issues = validate_operator_allowlist(root)
    assert safe, [i.to_dict() for i in issues]


def test_step193_validator_detects_unsafe_env_override(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    dst = tmp_path / "pkg"
    shutil.copytree(root, dst, ignore=shutil.ignore_patterns(".pytest_cache", "__pycache__", "*.pyc", "dist"))
    env_path = dst / ".env.example"
    text = env_path.read_text(encoding="utf-8")
    text = text.replace("LIVE_TRADING_ENABLED=false", "LIVE_TRADING_ENABLED=true")
    env_path.write_text(text, encoding="utf-8")
    result = validate_runtime_config(dst)
    assert result.status == "STEP193_RUNTIME_CONFIG_VALIDATION_FAILED"
    assert any(issue["key"] == "LIVE_TRADING_ENABLED" for issue in result.issues)


def test_step193_release_profile_excludes_local_operator_allowlist(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    release_zip = tmp_path / "release.zip"
    build = build_profile_zip(root, release_zip, profile="release", release_root_dir="crypto_ai_system_v5_release")
    assert build.status == "STEP191_RELEASE_PACKAGE_BUILD_OK"
    result = validate_runtime_config(root, release_zip=release_zip)
    assert result.release_required_files_present is True
    assert result.release_forbidden_files_absent is True
    assert result.release_profile_safe is True
