from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from src.crypto_ai_system.package_audit import build_profile_zip, inspect_release_zip


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def write_report(path: Path, result: dict) -> None:
    lines = [
        "# Step191 v5 Actual Release Package Builder",
        "",
        "## Purpose",
        "Step191 creates an actual release ZIP from the Step190 release profile manifest.",
        "",
        "## Release Package",
        f"- Output ZIP: `{result['release_build']['output_zip']}`",
        f"- ZIP file count: {result['release_build']['zip_file_count']}",
        f"- ZIP size bytes: {result['release_build']['zip_size_bytes']}",
        f"- SHA256: `{result['release_build']['sha256']}`",
        "",
        "## Release Exclusions",
        f"- Tests excluded: {result['release_build']['excluded_tests']}",
        f"- Runtime artifacts excluded: {result['release_build']['excluded_runtime_artifacts']}",
        f"- Step reports / validation outputs excluded: {result['release_build']['excluded_step_reports']}",
        "",
        "## Safety Boundary",
        "- No source package file is deleted.",
        "- No functional code is removed from the developer package.",
        "- No live order is executed.",
        "- No real adapter call is performed.",
        "- No Telegram real send is performed.",
        "- No auto-live strategy apply is performed.",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    root = Path(__file__).resolve().parent
    dist_dir = root / "dist"
    release_zip = dist_dir / "crypto_ai_system_v5_release_package.zip"
    build = build_profile_zip(root, release_zip, profile="release", release_root_dir="crypto_ai_system_v5_release")
    inspection = inspect_release_zip(release_zip)
    payload = {
        "status": "STEP191_V5_ACTUAL_RELEASE_PACKAGE_BUILDER_OK",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "release_build": build.to_dict(),
        "release_inspection": inspection,
        "release_zip_created": True,
        "developer_package_preserved": True,
        "destructive_action_performed": False,
        "functional_code_removed": False,
        "live_order_executed": False,
        "real_adapter_call_performed": False,
        "telegram_real_send": False,
        "auto_live_apply": False,
    }
    write_json(root / "storage/latest/step191_release_package_builder_result.json", payload)
    write_json(root / "data/reports/step191_release_package_builder_result.json", payload)
    write_json(root / "STEP191_V5_BUILD_VALIDATION.json", payload)
    write_report(root / "STEP191_V5_ACTUAL_RELEASE_PACKAGE_BUILDER_REPORT.md", payload)
    print("STEP191_V5_ACTUAL_RELEASE_PACKAGE_BUILDER_OK")
    print(f"release_zip: {release_zip.as_posix()}")
    print(f"zip_file_count: {build.zip_file_count}")
    print(f"zip_size_bytes: {build.zip_size_bytes}")
    print(f"excluded_tests: {build.excluded_tests}")
    print(f"excluded_runtime_artifacts: {build.excluded_runtime_artifacts}")
    print("live_order_executed: False")


if __name__ == "__main__":
    main()
