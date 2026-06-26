from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from src.crypto_ai_system.package_audit import (
    assert_package_preserves_required_paths,
    build_package_inventory,
    build_test_inventory,
    remove_safe_cleanup_candidates,
)


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def write_markdown(path: Path, inventory: dict, tests: dict, cleanup: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    missing = [k for k, v in inventory["protected_dirs_present"].items() if not v]
    lines = [
        "# Step189 v5 Package Audit + Test Inventory Cleanup",
        "",
        "## Purpose",
        "Step189 is a preserve-first package audit. It keeps functional code, compatibility wrappers, tests, docs, sample fixtures, and validation runners intact while identifying safe cleanup targets.",
        "",
        "## Inventory Summary",
        f"- Total files: {inventory['total_files']}",
        f"- Python files: {inventory['total_python_files']}",
        f"- Test files: {inventory['total_test_files']}",
        f"- Runner files: {inventory['total_runner_files']}",
        f"- Missing protected dirs: {missing if missing else 'none'}",
        "",
        "## Test Inventory",
        f"- Total test inventory count: {tests['total_tests']}",
        f"- Latest v5 test files: {len(tests['latest_v5_tests'])}",
        f"- Legacy root smoke tests preserved: {len(tests['legacy_root_tests'])}",
        "",
        "## Cleanup Policy",
        "- Automatically safe to remove: `__pycache__`, `.pytest_cache`, `*.pyc`, `.DS_Store`.",
        "- Not automatically removed: functional modules, wrapper modules, tests, docs, validation JSON, reports, sample fixtures, runtime snapshot examples.",
        f"- Safe cleanup candidates found: {cleanup['candidate_count']}",
        "",
        "## Runtime Artifact Policy",
        "Runtime artifacts are inventoried but not deleted by Step189 because some are used as fixtures or validation examples. A future release package can use an explicit allow/deny manifest.",
        "",
        "## Safety Conclusion",
        "No functional Step1~Step188 module is removed. Step189 only adds audit, inventory, and safe cleanup tooling.",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    root = Path(__file__).resolve().parent
    assert_package_preserves_required_paths(root)
    inventory = build_package_inventory(root).to_dict()
    tests = build_test_inventory(root).to_dict()
    cleanup = remove_safe_cleanup_candidates(root, dry_run=True)
    payload = {
        "status": "STEP189_V5_PACKAGE_AUDIT_CLEANUP_OK",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "inventory": inventory,
        "test_inventory": tests,
        "cleanup_dry_run": cleanup,
        "preserve_policy": "functional_modules_tests_docs_wrappers_preserved",
        "live_order_executed": False,
        "real_adapter_call_performed": False,
        "telegram_real_send": False,
    }
    write_json(root / "storage/latest/step189_package_audit_result.json", payload)
    write_json(root / "data/reports/step189_package_inventory.json", inventory)
    write_json(root / "data/reports/step189_test_inventory.json", tests)
    write_json(root / "STEP189_V5_BUILD_VALIDATION.json", payload)
    write_markdown(root / "STEP189_V5_PACKAGE_AUDIT_CLEANUP_REPORT.md", inventory, tests, cleanup)
    print("STEP189_V5_PACKAGE_AUDIT_CLEANUP_OK")
    print(f"total_files: {inventory['total_files']}")
    print(f"test_files: {inventory['total_test_files']}")
    print(f"runner_files: {inventory['total_runner_files']}")
    print(f"safe_cleanup_candidates: {cleanup['candidate_count']}")
    print("functional_code_removed: False")


if __name__ == "__main__":
    main()
