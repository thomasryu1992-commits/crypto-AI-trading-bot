from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from src.crypto_ai_system.package_audit import (
    assert_release_profile_is_safe,
    build_all_package_profiles,
    build_all_runtime_pruning_manifests,
)


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def write_report(path: Path, payload: dict) -> None:
    profiles = payload["package_profiles"]
    pruning = payload["runtime_pruning_manifests"]
    release = profiles["release"]
    developer = profiles["developer"]
    audit = profiles["audit"]
    lines = [
        "# Step190 v5 Release Package Profile + Runtime Artifact Pruning Manifest",
        "",
        "## Purpose",
        "Step190 separates package intent into developer, release, and audit profiles without deleting source package functionality.",
        "",
        "## Package Profiles",
        f"- Developer profile included files: {developer['included_count']}",
        f"- Developer profile excluded files: {developer['excluded_count']}",
        f"- Release profile included files: {release['included_count']}",
        f"- Release profile excluded files: {release['excluded_count']}",
        f"- Audit profile included files: {audit['included_count']}",
        f"- Audit profile excluded files: {audit['excluded_count']}",
        "",
        "## Release Profile Rules",
        "- Include runtime code, configs, selected runners, README, env example, and requirements.",
        "- Exclude tests, runtime logs, latest outputs, generated reports, validation JSON, and cache files.",
        "- Keep canonical `src/crypto_ai_system/` and runtime compatibility wrappers needed by existing runners.",
        "",
        "## Runtime Artifact Pruning",
        f"- Developer artifacts inventoried: {pruning['developer']['artifact_count']}",
        f"- Release artifacts marked for pruning: {pruning['release']['artifact_count']}",
        f"- Audit artifacts preserved as evidence: {pruning['audit']['artifact_count']}",
        "",
        "## Safety Boundary",
        "- Step190 performs manifest generation only.",
        "- No functional modules are removed.",
        "- No runtime artifact is deleted from the source package.",
        "- No live order, adapter call, Telegram send, or live strategy apply is performed.",
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    root = Path(__file__).resolve().parent
    assert_release_profile_is_safe(root)
    profiles = build_all_package_profiles(root)
    pruning = build_all_runtime_pruning_manifests(root)
    payload = {
        "status": "STEP190_V5_RELEASE_PACKAGE_PROFILE_OK",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "package_profiles": profiles,
        "runtime_pruning_manifests": pruning,
        "destructive_action_performed": False,
        "functional_code_removed": False,
        "live_order_executed": False,
        "real_adapter_call_performed": False,
        "telegram_real_send": False,
        "auto_live_apply": False,
    }
    write_json(root / "storage/latest/step190_release_package_profile_result.json", payload)
    write_json(root / "data/reports/step190_package_profiles.json", profiles)
    write_json(root / "data/reports/step190_runtime_pruning_manifest.json", pruning)
    write_json(root / "STEP190_V5_BUILD_VALIDATION.json", payload)
    write_report(root / "STEP190_V5_RELEASE_PACKAGE_PROFILE_REPORT.md", payload)
    print("STEP190_V5_RELEASE_PACKAGE_PROFILE_OK")
    print(f"developer_include_count: {profiles['developer']['included_count']}")
    print(f"release_include_count: {profiles['release']['included_count']}")
    print(f"release_pruned_runtime_artifacts: {pruning['release']['artifact_count']}")
    print("functional_code_removed: False")


if __name__ == "__main__":
    main()
