from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Literal, Optional

from .release_package_builder import build_profile_zip
from .release_smoke_validator import validate_release_package_install
from .runtime_config_validator import validate_runtime_config
from .secrets_policy import validate_secrets_policy
from crypto_ai_system.safety.safety_boundary_regression import SafetyBoundaryRegressionSuite

PreflightMode = Literal["dry_run", "production"]

DEFAULT_CUTOVER_CONFIRMATION_PHRASE = "CONFIRM_PRODUCTION_CUTOVER"


@dataclass
class PreflightCheck:
    name: str
    category: str
    status: str
    passed: bool
    blocking: bool
    severity: str
    message: str
    evidence: Dict[str, object] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


@dataclass
class ProductionCutoverPreflightResult:
    status: str
    mode: str
    root: str
    release_zip: str
    cutover_allowed: bool
    manual_approval_required: bool
    confirmation_phrase_required: bool
    production_acknowledged: bool
    confirmation_phrase_matched: bool
    check_count: int
    passed_count: int
    failed_count: int
    blocking_failure_count: int
    warning_count: int
    checks: List[Dict[str, object]]
    blocking_failures: List[Dict[str, object]]
    warnings: List[Dict[str, object]]
    release_zip_created: bool
    runtime_config_status: str
    secrets_policy_status: str
    release_smoke_status: str
    safety_regression_status: str
    timestamp_utc: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    destructive_action_performed: bool = False
    functional_code_removed: bool = False
    live_order_executed: bool = False
    real_adapter_call_performed: bool = False
    telegram_real_send: bool = False
    auto_live_apply: bool = False
    auto_recovery_execute: bool = False

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


def _status_to_passed(status: str, suffix: str = "_OK") -> bool:
    return str(status).endswith(suffix)


def _add_check(
    checks: List[PreflightCheck],
    *,
    name: str,
    category: str,
    passed: bool,
    blocking: bool,
    severity: str,
    message: str,
    evidence: Optional[Dict[str, object]] = None,
) -> None:
    checks.append(
        PreflightCheck(
            name=name,
            category=category,
            status="PASS" if passed else "FAIL",
            passed=passed,
            blocking=blocking,
            severity=severity,
            message=message,
            evidence=evidence or {},
        )
    )


def _read_json(path: Path) -> Dict[str, object]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def _has_local_production_inputs(root: Path) -> Dict[str, bool]:
    return {
        "env_file_present": (root / ".env").exists() or (root / ".env.production").exists(),
        "local_overrides_present": (root / "config/local_overrides.yaml").exists(),
        "operator_allowlist_present": (root / "config/operator_allowlist.json").exists(),
        "venue_credentials_present": (root / "secrets/venue_credentials.json").exists() or (root / "config/venue_credentials.json").exists(),
        "telegram_token_present": (root / "secrets/telegram_bot_token.txt").exists(),
    }


def _validate_production_ack(
    *,
    mode: PreflightMode,
    production_acknowledged: bool,
    confirmation_phrase: str | None,
    required_phrase: str,
) -> tuple[bool, bool]:
    if mode != "production":
        return False, False
    phrase_matched = str(confirmation_phrase or "") == required_phrase
    return bool(production_acknowledged), phrase_matched


def run_production_cutover_preflight(
    root: str | Path,
    *,
    mode: PreflightMode = "dry_run",
    release_zip: str | Path | None = None,
    production_acknowledged: bool = False,
    confirmation_phrase: str | None = None,
    required_confirmation_phrase: str = DEFAULT_CUTOVER_CONFIRMATION_PHRASE,
    run_release_smoke: bool = True,
    run_safety_regression: bool = True,
) -> ProductionCutoverPreflightResult:
    """Run a fail-closed production cutover preflight checklist.

    Step195 does not switch the system to live mode. It composes the earlier v5
    release, config, secrets, and safety validations into one cutover gate. In
    dry-run mode, the result must be useful for operators but must still report
    `cutover_allowed=False`.
    """
    root_path = Path(root).resolve()
    checks: List[PreflightCheck] = []

    if release_zip is None:
        release_zip_path = root_path / "dist" / "crypto_ai_system_v5_release_package.zip"
    else:
        release_zip_path = Path(release_zip).resolve()

    build_result = build_profile_zip(root_path, release_zip_path, profile="release", release_root_dir="crypto_ai_system_v5_release")
    release_zip_created = release_zip_path.exists()
    _add_check(
        checks,
        name="release_package_built",
        category="release",
        passed=release_zip_created and build_result.status == "STEP191_RELEASE_PACKAGE_BUILD_OK",
        blocking=True,
        severity="critical",
        message="Release package must be buildable from the release profile without destructive pruning.",
        evidence={"status": build_result.status, "zip_file_count": build_result.zip_file_count, "sha256": build_result.sha256},
    )

    runtime_result = validate_runtime_config(root_path, release_zip=release_zip_path)
    _add_check(
        checks,
        name="runtime_config_safe_defaults",
        category="config",
        passed=runtime_result.status == "STEP193_RUNTIME_CONFIG_VALIDATION_OK",
        blocking=True,
        severity="critical",
        message="Runtime config, .env.example, and release config must keep live-disabled safe defaults.",
        evidence={
            "status": runtime_result.status,
            "env_template_safe": runtime_result.env_template_safe,
            "settings_yaml_safe": runtime_result.settings_yaml_safe,
            "dangerous_override_count": runtime_result.dangerous_override_count,
        },
    )

    secrets_result = validate_secrets_policy(root_path, release_zip=release_zip_path)
    _add_check(
        checks,
        name="secrets_and_local_overrides_not_packaged",
        category="secrets",
        passed=secrets_result.status == "STEP194_SECRETS_POLICY_VALIDATION_OK",
        blocking=True,
        severity="critical",
        message="Secrets, credentials, .env, and local overrides must remain outside release ZIPs.",
        evidence={
            "status": secrets_result.status,
            "release_zip_safe": secrets_result.release_zip_safe,
            "leaked_secret_count": secrets_result.leaked_secret_count,
            "local_only_files_in_release": secrets_result.local_only_files_in_release,
        },
    )

    if run_release_smoke:
        smoke_result = validate_release_package_install(
            release_zip_path,
            extract_parent=root_path / "dist" / "step195_release_smoke_extract",
            expected_root_dir="crypto_ai_system_v5_release",
            smoke_runners=[
                "run_step188_v5_safety_boundary_regression.py",
                "run_step179_v5_daily_operation.py",
                "run_step193_v5_runtime_config_validation.py",
            ],
            runner_timeout_sec=45,
            cleanup_extract=True,
        )
    else:
        smoke_result = None
    release_smoke_status = smoke_result.status if smoke_result else "SKIPPED"
    _add_check(
        checks,
        name="release_package_standalone_smoke",
        category="release",
        passed=(smoke_result is not None and smoke_result.status == "STEP192_RELEASE_SMOKE_INSTALL_VALIDATION_OK") or not run_release_smoke,
        blocking=True,
        severity="critical",
        message="Release ZIP must extract cleanly, import key modules, and run approved dry-run smoke runners.",
        evidence=smoke_result.to_dict() if smoke_result else {"status": "SKIPPED"},
    )

    if run_safety_regression:
        safety_result = SafetyBoundaryRegressionSuite(root_path).run(write_output=True)
    else:
        safety_result = {"status": "SKIPPED", "passed": True}
    safety_status = str(safety_result.get("status"))
    _add_check(
        checks,
        name="safety_boundary_regression_passed",
        category="safety",
        passed=(not run_safety_regression) or safety_status == "STEP188_SAFETY_BOUNDARY_REGRESSION_OK",
        blocking=True,
        severity="critical",
        message="Live execution, live adapters, Telegram real sends, auto recovery, and disabled venue routing must remain blocked.",
        evidence={
            "status": safety_status,
            "passed_count": safety_result.get("passed_count"),
            "failed_count": safety_result.get("failed_count"),
            "live_order_executed": safety_result.get("live_order_executed"),
            "telegram_real_send": safety_result.get("telegram_real_send"),
        },
    )

    local_inputs = _has_local_production_inputs(root_path)
    local_inputs_ready = all(local_inputs.values())
    _add_check(
        checks,
        name="local_production_inputs_present",
        category="local_only",
        passed=local_inputs_ready if mode == "production" else True,
        blocking=(mode == "production"),
        severity="critical" if mode == "production" else "info",
        message="Production cutover requires local-only .env, local overrides, operator allowlist, venue credentials, and Telegram token outside the release package.",
        evidence=local_inputs,
    )

    ack_ok, phrase_ok = _validate_production_ack(
        mode=mode,
        production_acknowledged=production_acknowledged,
        confirmation_phrase=confirmation_phrase,
        required_phrase=required_confirmation_phrase,
    )
    _add_check(
        checks,
        name="manual_production_acknowledgement",
        category="operator_approval",
        passed=ack_ok if mode == "production" else True,
        blocking=(mode == "production"),
        severity="critical" if mode == "production" else "info",
        message="Production mode requires explicit human acknowledgement before live cutover can be approved.",
        evidence={"production_acknowledged": ack_ok, "mode": mode},
    )
    _add_check(
        checks,
        name="production_confirmation_phrase",
        category="operator_approval",
        passed=phrase_ok if mode == "production" else True,
        blocking=(mode == "production"),
        severity="critical" if mode == "production" else "info",
        message="Production mode requires the exact cutover confirmation phrase.",
        evidence={"required_phrase": required_confirmation_phrase, "confirmation_phrase_matched": phrase_ok, "mode": mode},
    )

    # Final fail-closed gates. Dry-run mode intentionally cannot allow cutover.
    blocking_failures = [c.to_dict() for c in checks if c.blocking and not c.passed]
    warnings = [c.to_dict() for c in checks if (not c.blocking and not c.passed) or c.severity in {"warning", "info"}]
    all_blocking_passed = len(blocking_failures) == 0
    cutover_allowed = bool(mode == "production" and all_blocking_passed and ack_ok and phrase_ok and local_inputs_ready)
    status = "STEP195_PRODUCTION_CUTOVER_PREFLIGHT_READY" if cutover_allowed else "STEP195_PRODUCTION_CUTOVER_PREFLIGHT_BLOCKED"
    if mode == "dry_run" and all(c.passed for c in checks if c.category not in {"operator_approval"}):
        status = "STEP195_PRODUCTION_CUTOVER_PREFLIGHT_DRY_RUN_OK"

    return ProductionCutoverPreflightResult(
        status=status,
        mode=mode,
        root=root_path.as_posix(),
        release_zip=release_zip_path.as_posix(),
        cutover_allowed=cutover_allowed,
        manual_approval_required=True,
        confirmation_phrase_required=True,
        production_acknowledged=ack_ok,
        confirmation_phrase_matched=phrase_ok,
        check_count=len(checks),
        passed_count=sum(1 for c in checks if c.passed),
        failed_count=sum(1 for c in checks if not c.passed),
        blocking_failure_count=len(blocking_failures),
        warning_count=len(warnings),
        checks=[c.to_dict() for c in checks],
        blocking_failures=blocking_failures,
        warnings=warnings,
        release_zip_created=release_zip_created,
        runtime_config_status=runtime_result.status,
        secrets_policy_status=secrets_result.status,
        release_smoke_status=release_smoke_status,
        safety_regression_status=safety_status,
    )


def write_production_cutover_preflight_result(result: ProductionCutoverPreflightResult, path: str | Path) -> None:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(result.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")


def render_production_cutover_preflight_report(result: ProductionCutoverPreflightResult) -> str:
    data = result.to_dict()
    lines = [
        "# Step195 v5 Production Cutover Preflight Checklist",
        "",
        "## Purpose",
        "Provide a fail-closed preflight gate before any production/live cutover is considered.",
        "",
        "## Result",
        f"- Status: `{data['status']}`",
        f"- Mode: `{data['mode']}`",
        f"- Cutover allowed: {data['cutover_allowed']}",
        f"- Passed checks: {data['passed_count']}/{data['check_count']}",
        f"- Blocking failures: {data['blocking_failure_count']}",
        f"- Release ZIP: `{data['release_zip']}`",
        "",
        "## Checklist",
    ]
    for check in result.checks:
        icon = "✅" if check["passed"] else "❌"
        block = "blocking" if check["blocking"] else "non-blocking"
        lines.append(f"- {icon} `{check['name']}` [{check['category']}/{block}/{check['severity']}] — {check['message']}")
    lines += [
        "",
        "## Safety Boundary",
        f"- destructive_action_performed: {data['destructive_action_performed']}",
        f"- functional_code_removed: {data['functional_code_removed']}",
        f"- live_order_executed: {data['live_order_executed']}",
        f"- real_adapter_call_performed: {data['real_adapter_call_performed']}",
        f"- telegram_real_send: {data['telegram_real_send']}",
        f"- auto_live_apply: {data['auto_live_apply']}",
        f"- auto_recovery_execute: {data['auto_recovery_execute']}",
        "",
        "## Operator note",
        "Dry-run mode can validate readiness, but it cannot approve production cutover. Production cutover requires local-only inputs, explicit acknowledgement, and the exact confirmation phrase.",
    ]
    return "\n".join(lines) + "\n"
