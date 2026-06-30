from __future__ import annotations

import re
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

EXPECTED_STEP = "Step286"
EXPECTED_PROJECT_VERSION = "step286_researchsignal_feature_lineage_fix"
EXPECTED_PYPROJECT_VERSION = "0.286.0"
DISABLED_WORDING = [
    "Live order execution: disabled",
    "Signed testnet execution: disabled",
    "Ready for signed testnet execution: false",
    "Testnet order submission: disabled",
    "External order submission: disabled",
    "Place order: disabled",
    "Cancel order: disabled",
    "Signed order executor: disabled",
    "API key value access: disabled",
    "Settings score-weight mutation: disabled",
]
SOURCE_EXCLUDED_PREFIXES = {"storage", "data/reports", "data/stores", "dist"}
VALIDATION_INCLUDED_PREFIXES = {"storage/latest", "storage/logs", "data/reports", "data/stores"}


@dataclass(frozen=True)
class StatusCheckResult:
    passed: bool
    failed_checks: list[str]
    details: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {"passed": self.passed, "failed_checks": self.failed_checks, "details": self.details}


def _read_text(root: Path, rel: str) -> str:
    return (root / rel).read_text(encoding="utf-8")


def _load_yaml(root: Path, rel: str) -> dict[str, Any]:
    return yaml.safe_load(_read_text(root, rel)) or {}


def _load_pyproject(root: Path) -> dict[str, Any]:
    return tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))


def _current_title(readme: str) -> str:
    return readme.splitlines()[0].strip() if readme.splitlines() else ""


def _source_prefixes_from_script(text: str) -> set[str]:
    return set(re.findall(r'"(storage|data/reports|data/stores|dist)"', text))


def validate_status_consistency(root: str | Path = ".") -> StatusCheckResult:
    root = Path(root).resolve()
    failed: list[str] = []
    readme = _read_text(root, "README.md")
    settings = _load_yaml(root, "config/settings.yaml")
    pyproject = _load_pyproject(root)
    workflow = _read_text(root, ".github/workflows/review_only_chain_validation.yml")
    source_package_script = _read_text(root, "scripts/build_source_package.py")
    audit_bundle_script = _read_text(root, "scripts/build_audit_bundle.py")

    title = _current_title(readme)
    project_version = (settings.get("project") or {}).get("version")
    py_version = ((pyproject.get("project") or {}).get("version"))

    if EXPECTED_STEP not in title:
        failed.append("readme_title_current_step_mismatch")
    if "Step273 Signed Testnet Adapter Contract Preflight" in title:
        failed.append("readme_title_stale_step273")
    if project_version != EXPECTED_PROJECT_VERSION:
        failed.append("settings_project_version_mismatch")
    if py_version != EXPECTED_PYPROJECT_VERSION:
        failed.append("pyproject_version_mismatch")
    if EXPECTED_STEP not in readme or EXPECTED_PROJECT_VERSION not in readme:
        failed.append("readme_missing_current_step_or_project_version")
    for wording in DISABLED_WORDING:
        if wording not in readme:
            failed.append(f"readme_missing_disabled_wording:{wording}")
    for pattern in ["tests/test_step282_*.py", "tests/test_step283_*.py", "tests/test_step284_*.py", "tests/test_step285_*.py", "tests/test_step286_*.py"]:
        if pattern not in workflow:
            failed.append(f"workflow_missing_focused_regression_pattern:{pattern}")
    source_prefixes = _source_prefixes_from_script(source_package_script)
    if not SOURCE_EXCLUDED_PREFIXES.issubset(source_prefixes):
        failed.append("source_package_missing_runtime_exclusions")
    for prefix in VALIDATION_INCLUDED_PREFIXES:
        if f'"{prefix}"' not in audit_bundle_script:
            failed.append(f"validation_bundle_missing_evidence_prefix:{prefix}")

    # Runtime safety invariants from settings.
    safety = settings.get("safety") or {}
    execution = settings.get("execution") or {}
    explicit_packet = (execution.get("explicit_signed_testnet_execution_approval_packet") or {})
    readiness_packet = (execution.get("signed_testnet_execution_readiness_packet") or {})
    signed_gate = (execution.get("signed_testnet_gate") or {})
    read_only_probe = (execution.get("signed_testnet_read_only_venue_probe_session") or {})
    runtime_flags = {
        "live_trading_enabled": safety.get("live_trading_enabled"),
        "testnet_signed_order_enabled": safety.get("testnet_signed_order_enabled"),
        "ready_for_signed_testnet_execution": explicit_packet.get("ready_for_signed_testnet_execution"),
        "testnet_order_submission_allowed": explicit_packet.get("testnet_order_submission_allowed"),
        "external_order_submission_allowed": explicit_packet.get("external_order_submission_allowed"),
        "external_order_submission_performed": explicit_packet.get("external_order_submission_performed"),
        "place_order_enabled": explicit_packet.get("place_order_enabled"),
        "cancel_order_enabled": explicit_packet.get("cancel_order_enabled"),
        "signed_order_executor_enabled": explicit_packet.get("signed_order_executor_enabled"),
        "readiness_place_order_enabled": readiness_packet.get("place_order_enabled"),
        "gate_place_order_enabled": signed_gate.get("place_order_enabled"),
        "probe_place_order_enabled": read_only_probe.get("place_order_enabled"),
    }
    for name, value in runtime_flags.items():
        if value is not False:
            failed.append(f"runtime_flag_not_false:{name}")

    details = {
        "readme_title": title,
        "settings_project_version": project_version,
        "pyproject_version": py_version,
        "source_package_runtime_exclusions": sorted(source_prefixes),
        "runtime_flags": runtime_flags,
    }
    return StatusCheckResult(passed=not failed, failed_checks=failed, details=details)


def main(argv: list[str] | None = None) -> int:
    argv = argv or sys.argv[1:]
    root = Path(argv[0]) if argv else Path(".")
    result = validate_status_consistency(root)
    print(result.to_dict())
    return 0 if result.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
