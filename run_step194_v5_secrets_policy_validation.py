from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from src.crypto_ai_system.package_audit import (
    build_profile_zip,
    validate_secrets_policy,
    write_secrets_policy_result,
)


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def write_report(path: Path, payload: dict) -> None:
    result = payload["secrets_policy_validation"]
    findings = result.get("findings", [])
    lines = [
        "# Step194 v5 Secrets Handling + Local Override Policy",
        "",
        "## Purpose",
        "Validate that real secrets, local overrides, venue credentials, Telegram tokens, and operator allowlists remain local-only and out of release packages.",
        "",
        "## Result",
        f"- Status: `{result['status']}`",
        f"- Gitignore safe: {result['gitignore_safe']}",
        f"- Env example safe: {result['env_example_safe']}",
        f"- Local override policy safe: {result['local_override_policy_safe']}",
        f"- Release ZIP safe: {result['release_zip_safe']}",
        f"- Secret value findings: {result['secret_value_findings_count']}",
        f"- Leaked secret count: {result['leaked_secret_count']}",
        "",
        "## Local-only files detected in developer tree",
    ]
    local_only = result.get("local_only_files_detected", [])
    if not local_only:
        lines.append("- None")
    else:
        for item in local_only[:50]:
            lines.append(f"- `{item}`")
    lines += [
        "",
        "## Release leak checks",
        f"- Local-only files in release: {result.get('local_only_files_in_release', [])}",
        f"- Forbidden secret files in release: {result.get('forbidden_secret_files_in_release', [])}",
        "",
        "## Findings",
    ]
    if not findings:
        lines.append("- None")
    else:
        for finding in findings[:80]:
            lines.append(f"- [{finding['severity']}] {finding['kind']} `{finding['path']}` {finding.get('key') or ''} — {finding['message']}")
    lines += [
        "",
        "## Safety Boundary",
        f"- destructive_action_performed: {result['destructive_action_performed']}",
        f"- functional_code_removed: {result['functional_code_removed']}",
        f"- live_order_executed: {result['live_order_executed']}",
        f"- real_adapter_call_performed: {result['real_adapter_call_performed']}",
        f"- telegram_real_send: {result['telegram_real_send']}",
        f"- auto_live_apply: {result['auto_live_apply']}",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    root = Path(__file__).resolve().parent
    dist_dir = root / "dist"
    release_zip = dist_dir / "crypto_ai_system_v5_release_package.zip"
    build = build_profile_zip(root, release_zip, profile="release", release_root_dir="crypto_ai_system_v5_release")
    result = validate_secrets_policy(root, release_zip=release_zip)
    write_secrets_policy_result(result, root / "storage/latest/step194_secrets_policy_validation_result.json")
    payload = {
        "status": "STEP194_V5_SECRETS_POLICY_VALIDATION_OK" if result.status.endswith("_OK") else "STEP194_V5_SECRETS_POLICY_VALIDATION_FAILED",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "release_build": build.to_dict(),
        "secrets_policy_validation": result.to_dict(),
        "release_zip_created": True,
        "destructive_action_performed": False,
        "functional_code_removed": False,
        "live_order_executed": False,
        "real_adapter_call_performed": False,
        "telegram_real_send": False,
        "auto_live_apply": False,
    }
    write_json(root / "data/reports/step194_secrets_policy_validation_result.json", payload)
    write_json(root / "STEP194_V5_BUILD_VALIDATION.json", payload)
    write_report(root / "STEP194_V5_SECRETS_HANDLING_LOCAL_OVERRIDE_POLICY_REPORT.md", payload)
    if result.status != "STEP194_SECRETS_POLICY_VALIDATION_OK":
        raise SystemExit(json.dumps(payload, indent=2, ensure_ascii=False))
    print("STEP194_V5_SECRETS_POLICY_VALIDATION_OK")
    print(f"gitignore_safe: {result.gitignore_safe}")
    print(f"env_example_safe: {result.env_example_safe}")
    print(f"local_override_policy_safe: {result.local_override_policy_safe}")
    print(f"release_zip_safe: {result.release_zip_safe}")
    print(f"leaked_secret_count: {result.leaked_secret_count}")
    print("live_order_executed: False")
    print("telegram_real_send: False")


if __name__ == "__main__":
    main()
