from __future__ import annotations

import json
from pathlib import Path

from src.crypto_ai_system.package_audit import (
    build_profile_zip,
    validate_runtime_config,
    write_runtime_config_validation_result,
)


def write_report(path: Path, payload: dict) -> None:
    issues = payload.get("issues", [])
    lines = [
        "# Step193 v5 Runtime Config Validation + Env Template Hardening",
        "",
        "## Purpose",
        "Validate release runtime defaults, `.env.example`, `config/settings.yaml`, and operator allowlist safety boundaries.",
        "",
        "## Result",
        f"- Status: `{payload['status']}`",
        f"- Env template safe: {payload['env_template_safe']}",
        f"- Settings YAML safe: {payload['settings_yaml_safe']}",
        f"- Operator allowlist safe: {payload['operator_allowlist_safe']}",
        f"- Release profile safe: {payload['release_profile_safe']}",
        f"- Required env keys present: {payload['required_env_keys_present']}",
        f"- Required config sections present: {payload['required_config_sections_present']}",
        f"- Dangerous override count: {payload['dangerous_override_count']}",
        "",
        "## Safety Boundary",
        f"- live_order_executed: {payload['live_order_executed']}",
        f"- real_adapter_call_performed: {payload['real_adapter_call_performed']}",
        f"- telegram_real_send: {payload['telegram_real_send']}",
        f"- auto_live_apply: {payload['auto_live_apply']}",
        f"- destructive_action_performed: {payload['destructive_action_performed']}",
        "",
        "## Issues",
    ]
    if not issues:
        lines.append("- None")
    else:
        for issue in issues[:50]:
            lines.append(f"- [{issue['severity']}] {issue['source']}::{issue['key']} expected={issue['expected']} actual={issue['actual']} — {issue['message']}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    root = Path(__file__).resolve().parent
    dist_dir = root / "dist"
    release_zip = dist_dir / "crypto_ai_system_v5_release_package.zip"
    build_profile_zip(root, release_zip, profile="release", release_root_dir="crypto_ai_system_v5_release")
    result = validate_runtime_config(root, release_zip=release_zip)
    payload = write_runtime_config_validation_result(root, result)
    write_report(root / "STEP193_V5_RUNTIME_CONFIG_VALIDATION_REPORT.md", payload)
    if result.status != "STEP193_RUNTIME_CONFIG_VALIDATION_OK":
        raise SystemExit(json.dumps(payload, indent=2, ensure_ascii=False))
    print("STEP193_V5_RUNTIME_CONFIG_VALIDATION_OK")
    print(f"env_template_safe: {result.env_template_safe}")
    print(f"settings_yaml_safe: {result.settings_yaml_safe}")
    print(f"operator_allowlist_safe: {result.operator_allowlist_safe}")
    print(f"release_profile_safe: {result.release_profile_safe}")
    print(f"dangerous_override_count: {result.dangerous_override_count}")
    print("live_order_executed: False")
    print("telegram_real_send: False")


if __name__ == "__main__":
    main()
