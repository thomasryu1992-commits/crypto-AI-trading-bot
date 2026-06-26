from __future__ import annotations

import json
from pathlib import Path

from src.crypto_ai_system.package_audit import (
    build_profile_zip,
    validate_release_package_install,
    write_release_smoke_result,
)


def write_report(path: Path, payload: dict) -> None:
    runners = payload.get("smoke_runner_results", [])
    lines = [
        "# Step192 v5 Release Package Smoke Test + Install Validation",
        "",
        "## Purpose",
        "Validate that the generated release ZIP can run as a standalone package after extraction.",
        "",
        "## Release ZIP",
        f"- Release ZIP: `{payload['release_zip']}`",
        f"- ZIP files: {payload['zip_file_count']}",
        f"- SHA256: `{payload['sha256']}`",
        "",
        "## Validation",
        f"- Required files present: {payload['required_files_present']}",
        f"- Forbidden files absent: {payload['forbidden_files_absent']}",
        f"- Imports OK: {payload['imports_ok']}",
        f"- Smoke runners OK: {payload['smoke_runners_ok']}",
        "",
        "## Smoke Runners",
    ]
    for runner in runners:
        lines.append(f"- `{runner['runner']}` → passed={runner['passed']} returncode={runner['returncode']}")
    lines += [
        "",
        "## Safety Boundary",
        f"- live_order_executed: {payload['live_order_executed']}",
        f"- real_adapter_call_performed: {payload['real_adapter_call_performed']}",
        f"- telegram_real_send: {payload['telegram_real_send']}",
        f"- auto_live_apply: {payload['auto_live_apply']}",
        f"- destructive_action_performed: {payload['destructive_action_performed']}",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    root = Path(__file__).resolve().parent
    dist_dir = root / "dist"
    release_zip = dist_dir / "crypto_ai_system_v5_release_package.zip"
    if not release_zip.exists():
        build_profile_zip(root, release_zip, profile="release", release_root_dir="crypto_ai_system_v5_release")
    extract_dir = root / "dist" / "step192_release_install_smoke"
    result = validate_release_package_install(release_zip, extract_parent=extract_dir, cleanup_extract=False)
    payload = write_release_smoke_result(root, result)
    write_report(root / "STEP192_V5_RELEASE_SMOKE_INSTALL_VALIDATION_REPORT.md", payload)
    if result.status != "STEP192_RELEASE_SMOKE_INSTALL_VALIDATION_OK":
        raise SystemExit(json.dumps(payload, indent=2, ensure_ascii=False))
    print("STEP192_V5_RELEASE_SMOKE_INSTALL_VALIDATION_OK")
    print(f"release_zip: {release_zip.as_posix()}")
    print(f"extract_root: {result.extract_root}")
    print(f"zip_file_count: {result.zip_file_count}")
    print(f"required_files_present: {result.required_files_present}")
    print(f"forbidden_files_absent: {result.forbidden_files_absent}")
    print(f"imports_ok: {result.imports_ok}")
    print(f"smoke_runners_ok: {result.smoke_runners_ok}")
    print("live_order_executed: False")
    print("telegram_real_send: False")


if __name__ == "__main__":
    main()
