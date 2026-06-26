from __future__ import annotations

import json
import re
import zipfile
from dataclasses import asdict, dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Dict, Iterable, List, Mapping, Sequence

import yaml

SAFE_FALSE_ENV_DEFAULTS = {
    "LIVE_TRADING_ENABLED",
    "ALLOW_LIVE_TRADING",
    "ENABLE_REAL_ORDERS",
    "EXCHANGE_ORDER_ENABLED",
    "ENABLE_TESTNET_ORDERS",
    "TESTNET_SIGNED_ORDER_ENABLED",
    "ENABLE_LIVE_ADAPTERS",
    "LIVE_ADAPTER_ENABLED",
    "HOT_PATH_ALLOW_LIVE_EXECUTION",
    "SHADOW_EXECUTION_ALLOW_LIVE_ORDER",
    "TELEGRAM_ENABLED",
    "TELEGRAM_SEND_APPROVED",
    "STANDX_AUTH_ENABLED",
    "STANDX_AUTH_ADAPTER_REFRESH_ALLOWED",
    "OPERATOR_KILL_SWITCH_WRITE_ALLOWED",
    "OPERATOR_REDUCE_LIVE_ENABLED",
    "OPERATOR_CLOSE_LIVE_ENABLED",
    "RECOVERY_AUTO_EXECUTE",
    "PRICE_CSV_LIVE_ORDER_SOURCE_ALLOWED",
    "SAMPLE_LIVE_ORDER_SOURCE_ALLOWED",
    "FALLBACK_LIVE_ORDER_SOURCE_ALLOWED",
    "OPTIONAL_RESEARCH_COLLECTORS_LIVE_ORDER_SOURCE_ALLOWED",
    "PRODUCTION_CUTOVER_ENABLED",
    "LIVE_CUTOVER_ALLOWED",
}

SAFE_TRUE_ENV_DEFAULTS = {
    "TELEGRAM_DRY_RUN",
    "HOT_PATH_ENABLED",
    "HOT_PATH_PUBLISH_EVENTS",
    "COLD_PATH_ENABLED",
    "PARALLEL_GATE_RUNNER_ENABLED",
    "SHADOW_EXECUTION_ENABLED",
    "SHADOW_ACK_SIMULATION_ENABLED",
    "RECOVERY_REQUIRE_CONFIRMATION",
    "VENUE_CONTROL_ENABLED",
    "PRODUCTION_CUTOVER_REQUIRE_MANUAL_ACK",
    "PRODUCTION_CUTOVER_PREFLIGHT_REQUIRED",
}

SAFE_EXACT_ENV_DEFAULTS = {
    "TRADING_MODE": "paper",
    "TELEGRAM_DELIVERY_MODE": "dry_run",
    "SCHEDULER_ENABLED": "false",
    "SCHEDULER_FAILURE_ALERT_MODE": "dry_run",
    "EVENT_BUS_BACKEND": "local_jsonl",
    "STANDX_AUTH_TOKEN_MISSING_BEHAVIOR": "block_order",
    "STANDX_AUTH_REFRESH_FAILURE_BEHAVIOR": "mark_venue_degraded",
    "SUPPORTED_EXECUTION_VENUES": "extended,hyperliquid,standx",
    "PRODUCTION_PREFLIGHT_MODE": "dry_run",
    "PRODUCTION_CUTOVER_CONFIRMATION_PHRASE": "CONFIRM_PRODUCTION_CUTOVER",
}

REQUIRED_ENV_KEYS = sorted(SAFE_FALSE_ENV_DEFAULTS | SAFE_TRUE_ENV_DEFAULTS | set(SAFE_EXACT_ENV_DEFAULTS))

REQUIRED_CONFIG_SECTIONS = [
    "safety",
    "trading",
    "telegram",
    "venue",
    "venue.source_policy",
    "event_bus",
    "hot_path",
    "cold_path",
    "parallel_gate_runner",
    "hot_path_timeouts",
    "shadow_execution",
    "standx_auth",
    "incident_response",
    "venue_control",
]

REQUIRED_RELEASE_RUNTIME_FILES = [
    ".env.example",
    "config/settings.yaml",
    "config/operator_allowlist.example.json",
    "run_step193_v5_runtime_config_validation.py",
    "src/crypto_ai_system/package_audit/runtime_config_validator.py",
]

FORBIDDEN_RELEASE_RUNTIME_FILES = [
    "config/operator_allowlist.json",
    "config/local_overrides.yaml",
    "config/venue_credentials.json",
    "config/secrets.yaml",
    "secrets/venue_credentials.json",
    "secrets/telegram_bot_token.txt",
    "secrets/standx_auth_token.json",
]

CONTROL_COMMANDS_REQUIRING_CONFIRMATION = [
    "/kill",
    "/reduce",
    "/close",
    "/recover",
    "/resume",
    "/disable-venue",
    "/enable-venue",
]


@dataclass
class RuntimeConfigIssue:
    source: str
    key: str
    severity: str
    expected: object
    actual: object
    message: str

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


@dataclass
class RuntimeConfigValidationResult:
    status: str
    root: str
    env_template_safe: bool
    settings_yaml_safe: bool
    operator_allowlist_safe: bool
    release_profile_safe: bool
    required_config_sections_present: bool
    required_env_keys_present: bool
    dangerous_override_count: int
    issue_count: int
    issues: List[Dict[str, object]]
    checked_env_keys: int
    checked_config_sections: int
    release_required_files_present: bool
    release_forbidden_files_absent: bool
    live_order_executed: bool = False
    real_adapter_call_performed: bool = False
    telegram_real_send: bool = False
    auto_live_apply: bool = False
    destructive_action_performed: bool = False

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


def _to_bool(value: object) -> bool | None:
    if isinstance(value, bool):
        return value
    if value is None:
        return None
    text = str(value).strip().strip('"').strip("'").lower()
    if text in {"true", "1", "yes", "y", "on"}:
        return True
    if text in {"false", "0", "no", "n", "off", ""}:
        return False
    return None


def parse_env_template(path: str | Path) -> Dict[str, str]:
    env_path = Path(path)
    values: Dict[str, str] = {}
    if not env_path.exists():
        return values
    pattern = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)=(.*)$")
    for line in env_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        match = pattern.match(stripped)
        if match:
            values[match.group(1)] = match.group(2).strip()
    return values


def load_settings_yaml(path: str | Path) -> Dict[str, object]:
    settings_path = Path(path)
    if not settings_path.exists():
        return {}
    loaded = yaml.safe_load(settings_path.read_text(encoding="utf-8"))
    return loaded or {}


def _nested_get(mapping: Mapping[str, object], dotted: str) -> object:
    current: object = mapping
    for part in dotted.split("."):
        if not isinstance(current, Mapping) or part not in current:
            return None
        current = current[part]
    return current


def _add_issue(issues: List[RuntimeConfigIssue], source: str, key: str, expected: object, actual: object, message: str, severity: str = "error") -> None:
    issues.append(RuntimeConfigIssue(source=source, key=key, severity=severity, expected=expected, actual=actual, message=message))


def validate_env_template(root: str | Path) -> tuple[bool, bool, List[RuntimeConfigIssue]]:
    root_path = Path(root)
    env = parse_env_template(root_path / ".env.example")
    issues: list[RuntimeConfigIssue] = []

    for key in REQUIRED_ENV_KEYS:
        if key not in env:
            _add_issue(issues, "env", key, "present", None, "Required safety env key is missing.")

    for key in SAFE_FALSE_ENV_DEFAULTS:
        actual = env.get(key)
        if actual is not None and _to_bool(actual) is not False:
            _add_issue(issues, "env", key, False, actual, "Default must remain disabled/false in release template.")

    for key in SAFE_TRUE_ENV_DEFAULTS:
        actual = env.get(key)
        if actual is not None and _to_bool(actual) is not True:
            _add_issue(issues, "env", key, True, actual, "Default must remain enabled/true for safe dry-run plumbing.")

    for key, expected in SAFE_EXACT_ENV_DEFAULTS.items():
        actual = env.get(key)
        if actual is not None and str(actual).strip().strip('"').strip("'") != expected:
            _add_issue(issues, "env", key, expected, actual, "Default value is not release-safe.")

    approval_phrase = env.get("TELEGRAM_SEND_APPROVAL_PHRASE", "")
    if approval_phrase.strip():
        _add_issue(
            issues,
            "env",
            "TELEGRAM_SEND_APPROVAL_PHRASE",
            "empty",
            approval_phrase,
            "Approval phrase must be blank in the template so real send cannot be armed accidentally.",
        )

    return len(issues) == 0, all(key in env for key in REQUIRED_ENV_KEYS), issues


def validate_settings_yaml(root: str | Path) -> tuple[bool, bool, List[RuntimeConfigIssue]]:
    root_path = Path(root)
    settings = load_settings_yaml(root_path / "config" / "settings.yaml")
    issues: list[RuntimeConfigIssue] = []

    for section in REQUIRED_CONFIG_SECTIONS:
        if _nested_get(settings, section) is None:
            _add_issue(issues, "settings", section, "present", None, "Required config section is missing.")

    checks = {
        "safety.live_trading_enabled": False,
        "safety.testnet_signed_order_enabled": False,
        "trading.allow_live_orders": False,
        "telegram.enabled": False,
        "telegram.dry_run": True,
        "step165.telegram_delivery_mode": "dry_run",
        "step165.telegram_dry_run": True,
        "step165.scheduler_enabled": False,
        "step167.telegram_send_approval.send_approved": False,
        "hot_path.allow_live_execution": False,
        "hot_path.publish_events": True,
        "cold_path.enabled": True,
        "parallel_gate_runner.enabled": True,
        "shadow_execution.allow_live_order": False,
        "shadow_execution.ack_simulation_enabled": True,
        "standx_auth.enabled": False,
        "standx_auth.adapter_refresh_allowed": False,
        "incident_response.recovery_auto_execute": False,
        "incident_response.require_confirmation_for_recovery_commands": True,
        "venue_control.enabled": True,
        "venue_control.local_flag_only": True,
        "venue.source_policy.price_csv_live_order_source_allowed": False,
        "venue.source_policy.sample_live_order_source_allowed": False,
        "venue.source_policy.fallback_live_order_source_allowed": False,
        "venue.source_policy.optional_research_collectors_live_order_source_allowed": False,
    }
    for key, expected in checks.items():
        actual = _nested_get(settings, key)
        if actual != expected:
            _add_issue(issues, "settings", key, expected, actual, "Config default is not release-safe.")

    trading_mode = _nested_get(settings, "trading.mode")
    if trading_mode not in {"paper", "shadow"}:
        _add_issue(issues, "settings", "trading.mode", "paper|shadow", trading_mode, "Release default trading mode must not be live.")

    supported = _nested_get(settings, "venue.supported_execution_venues") or []
    if sorted(supported) != ["extended", "hyperliquid", "standx"]:
        _add_issue(issues, "settings", "venue.supported_execution_venues", ["extended", "hyperliquid", "standx"], supported, "Only the three v5 venues should be enabled in config.")

    timeouts = _nested_get(settings, "hot_path_timeouts") or {}
    budget = timeouts.get("total_hot_path_budget_ms") if isinstance(timeouts, Mapping) else None
    if budget is None or float(budget) > 500:
        _add_issue(issues, "settings", "hot_path_timeouts.total_hot_path_budget_ms", "<=500", budget, "Hot Path budget should stay bounded.", severity="warning")

    return len([i for i in issues if i.severity == "error"]) == 0, all(_nested_get(settings, s) is not None for s in REQUIRED_CONFIG_SECTIONS), issues


def validate_operator_allowlist(root: str | Path) -> tuple[bool, List[RuntimeConfigIssue]]:
    root_path = Path(root)
    path = root_path / "config" / "operator_allowlist.example.json"
    issues: list[RuntimeConfigIssue] = []
    if not path.exists():
        _add_issue(issues, "operator_allowlist", "config/operator_allowlist.example.json", "present", None, "Operator allowlist example is required.")
        return False, issues
    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("allow_unknown_read_only") is not False:
        _add_issue(issues, "operator_allowlist", "allow_unknown_read_only", False, payload.get("allow_unknown_read_only"), "Unknown operators must fail closed by default.")
    if payload.get("fail_closed") is not True:
        _add_issue(issues, "operator_allowlist", "fail_closed", True, payload.get("fail_closed"), "Access control must fail closed.")
    if not payload.get("emergency_confirmation_phrase"):
        _add_issue(issues, "operator_allowlist", "emergency_confirmation_phrase", "non-empty", None, "Emergency commands require a confirmation phrase.")
    required = set(CONTROL_COMMANDS_REQUIRING_CONFIRMATION)
    actual = set(payload.get("require_confirmation_for") or [])
    missing = sorted(required - actual)
    if missing:
        _add_issue(issues, "operator_allowlist", "require_confirmation_for", sorted(required), sorted(actual), f"Missing confirmation commands: {missing}")
    operators = payload.get("operators") or {}
    if not operators:
        _add_issue(issues, "operator_allowlist", "operators", "non-empty example", operators, "Example allowlist should document roles.")
    return len(issues) == 0, issues


def _strip_zip_root(names: Sequence[str]) -> List[str]:
    files = [name for name in names if not name.endswith("/")]
    roots = {Path(name).parts[0] for name in files if Path(name).parts}
    root = sorted(roots)[0] if len(roots) == 1 else ""
    stripped: list[str] = []
    for name in files:
        parts = Path(name).parts
        stripped.append("/".join(parts[1:]) if root and parts and parts[0] == root else name)
    return stripped


def validate_release_profile_runtime_files(release_zip: str | Path | None) -> tuple[bool, bool, List[RuntimeConfigIssue]]:
    issues: list[RuntimeConfigIssue] = []
    if release_zip is None:
        return True, True, issues
    path = Path(release_zip)
    if not path.exists():
        _add_issue(issues, "release_zip", "release_zip", "present", path.as_posix(), "Release ZIP does not exist.")
        return False, False, issues
    with zipfile.ZipFile(path, "r") as zf:
        stripped = set(_strip_zip_root(zf.namelist()))
    missing = [rel for rel in REQUIRED_RELEASE_RUNTIME_FILES if rel not in stripped]
    forbidden = [rel for rel in FORBIDDEN_RELEASE_RUNTIME_FILES if rel in stripped]
    for rel in missing:
        _add_issue(issues, "release_zip", rel, "present", None, "Required runtime config file is missing from release ZIP.")
    for rel in forbidden:
        _add_issue(issues, "release_zip", rel, "absent", "present", "Local operator allowlist must not be shipped in release ZIP.")
    return len(missing) == 0, len(forbidden) == 0, issues


def validate_runtime_config(root: str | Path, *, release_zip: str | Path | None = None) -> RuntimeConfigValidationResult:
    root_path = Path(root).resolve()
    env_safe, env_required_present, env_issues = validate_env_template(root_path)
    settings_safe, sections_present, settings_issues = validate_settings_yaml(root_path)
    allowlist_safe, allowlist_issues = validate_operator_allowlist(root_path)
    release_required_present, release_forbidden_absent, release_issues = validate_release_profile_runtime_files(release_zip)
    issues = env_issues + settings_issues + allowlist_issues + release_issues
    dangerous = [i for i in issues if i.severity == "error"]
    status = "STEP193_RUNTIME_CONFIG_VALIDATION_OK" if not dangerous else "STEP193_RUNTIME_CONFIG_VALIDATION_FAILED"
    return RuntimeConfigValidationResult(
        status=status,
        root=root_path.as_posix(),
        env_template_safe=env_safe,
        settings_yaml_safe=settings_safe,
        operator_allowlist_safe=allowlist_safe,
        release_profile_safe=release_required_present and release_forbidden_absent,
        required_config_sections_present=sections_present,
        required_env_keys_present=env_required_present,
        dangerous_override_count=len(dangerous),
        issue_count=len(issues),
        issues=[i.to_dict() for i in issues],
        checked_env_keys=len(REQUIRED_ENV_KEYS),
        checked_config_sections=len(REQUIRED_CONFIG_SECTIONS),
        release_required_files_present=release_required_present,
        release_forbidden_files_absent=release_forbidden_absent,
    )


def write_runtime_config_validation_result(root: str | Path, result: RuntimeConfigValidationResult) -> Dict[str, object]:
    root_path = Path(root)
    payload = result.to_dict()
    latest = root_path / "storage" / "latest"
    latest.mkdir(parents=True, exist_ok=True)
    (latest / "step193_runtime_config_validation_result.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    report_dir = root_path / "data" / "reports"
    report_dir.mkdir(parents=True, exist_ok=True)
    (report_dir / "step193_runtime_config_validation_report.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return payload
