from __future__ import annotations

import json
import re
import zipfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Mapping, Sequence

import yaml

# Step194 treats these as local-only operator/runtime secrets. They may exist on an
# operator machine, but they must not be committed or included in a release ZIP.
LOCAL_ONLY_PATHS = {
    ".env",
    ".env.local",
    ".env.production",
    "config/local_overrides.yaml",
    "config/operator_allowlist.json",
    "config/venue_credentials.json",
    "config/secrets.yaml",
    "secrets/venue_credentials.json",
    "secrets/telegram_bot_token.txt",
    "secrets/standx_auth_token.json",
    "secrets/binance_api_key.json",
    "secrets/extended_api_key.json",
    "secrets/hyperliquid_wallet.json",
}

LOCAL_ONLY_PREFIXES = (
    "secrets/live/",
    "secrets/local/",
    "secrets/prod/",
    "secrets/production/",
)

ALLOWED_SECRET_EXAMPLE_SUFFIXES = (
    ".example",
    ".example.json",
    ".example.yaml",
    ".example.yml",
    ".example.env",
)

REQUIRED_GITIGNORE_PATTERNS = [
    ".env",
    ".env.local",
    ".env.production",
    ".env.*",
    "!.env.example",
    "config/local_overrides.yaml",
    "config/operator_allowlist.json",
    "config/venue_credentials.json",
    "config/secrets.yaml",
    "secrets/*",
    "!secrets/.gitkeep",
    "!secrets/*.example.json",
    "!secrets/*.example.yaml",
    "!secrets/*.example.yml",
]

FORBIDDEN_RELEASE_PATHS = sorted(LOCAL_ONLY_PATHS | {
    "secrets/google_service_account.json",
    "secrets/service_account.json",
    "secrets/.env",
})

SECRET_KEYWORDS = (
    "API_KEY",
    "API_SECRET",
    "BOT_TOKEN",
    "CHAT_ID",
    "PRIVATE_KEY",
    "SECRET",
    "ACCESS_TOKEN",
    "REFRESH_TOKEN",
    "WALLET_PRIVATE_KEY",
    "MNEMONIC",
    "SEED_PHRASE",
)

PLACEHOLDER_VALUES = {
    "",
    "replace_me",
    "your_token_here",
    "your-api-key",
    "your_api_key",
    "your-secret",
    "your_secret",
    "dummy",
    "placeholder",
    "changeme",
    "none",
    "null",
    "not_set",
    "example",
    "dry_run",
}

SENSITIVE_VALUE_PATTERNS = [
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |)?PRIVATE KEY-----"),
    re.compile(r"xox[baprs]-[A-Za-z0-9-]{20,}"),
    re.compile(r"sk-[A-Za-z0-9_\-]{20,}"),
    re.compile(r"\b\d{8,12}:[A-Za-z0-9_\-]{25,}\b"),  # Telegram-style bot token
    re.compile(r"\b[A-Fa-f0-9]{64}\b"),  # likely private key / HMAC secret
]

SAFE_TO_SCAN_SUFFIXES = {".env", ".example", ".txt", ".json", ".yaml", ".yml", ".py", ".md"}
SCAN_DIR_EXCLUDES = {
    ".git",
    ".pytest_cache",
    "__pycache__",
    "dist",
    "storage/latest",
    "storage/logs",
    "data/events",
    "data/reports",
    "data/telegram",
}


@dataclass
class SecretPolicyFinding:
    path: str
    kind: str
    severity: str
    message: str
    key: str | None = None
    redacted_value: str | None = None

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


@dataclass
class SecretsPolicyValidationResult:
    status: str
    root: str
    gitignore_safe: bool
    env_example_safe: bool
    local_override_policy_safe: bool
    release_zip_safe: bool
    required_gitignore_patterns_present: bool
    local_only_files_detected: List[str]
    local_only_files_in_release: List[str]
    forbidden_secret_files_in_release: List[str]
    secret_value_findings_count: int
    leaked_secret_count: int
    finding_count: int
    findings: List[Dict[str, object]]
    files_scanned: int
    release_zip_checked: bool
    destructive_action_performed: bool = False
    functional_code_removed: bool = False
    live_order_executed: bool = False
    real_adapter_call_performed: bool = False
    telegram_real_send: bool = False
    auto_live_apply: bool = False

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


def _rel(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()


def _read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return path.read_text(encoding="utf-8", errors="ignore")


def _is_placeholder(value: object) -> bool:
    if value is None:
        return True
    text = str(value).strip().strip('"').strip("'")
    if text.lower() in PLACEHOLDER_VALUES:
        return True
    if "REPLACE_ME" in text or "your-" in text.lower() or "your_" in text.lower():
        return True
    if "BEGIN PRIVATE KEY" in text and "REPLACE_ME" in text:
        return True
    return False


def _redact(value: object) -> str:
    text = str(value)
    if len(text) <= 8:
        return "***"
    return f"{text[:4]}...{text[-4:]}"


def _is_secret_key_name(key: str) -> bool:
    upper = key.upper()
    # Configuration keys that describe where secrets live or how failures behave are not secrets.
    safe_suffixes = (
        "_FILE", "_PATH", "_DIR", "_BEHAVIOR", "_SOURCE", "_MODE", "_ENABLED",
        "_ALLOWED", "_ALLOW", "_REQUIRED", "_REQUIRE", "_PHRASE", "_TTL", "_RATIO",
        "_VALIDATION", "_POLICY", "_SCAN", "_EXAMPLE", "_ONLY",
    )
    if upper.endswith(safe_suffixes):
        return False
    if any(marker in upper for marker in {"SECRETS_POLICY", "SECRET_SCAN", "INCLUDE_SECRETS", "LOCAL_ONLY", "FAIL_ON_SECRET", "ALLOW_REAL_SECRET", "RELEASE_INCLUDE_SECRET"}):
        return False
    if upper in {"STANDX_AUTH_TOKEN_MISSING_BEHAVIOR", "STANDX_AUTH_REFRESH_FAILURE_BEHAVIOR"}:
        return False
    return any(token in upper for token in SECRET_KEYWORDS)


def _is_local_only_rel(rel: str) -> bool:
    if rel in LOCAL_ONLY_PATHS:
        return True
    if any(rel.startswith(prefix) for prefix in LOCAL_ONLY_PREFIXES):
        return True
    if rel.startswith("secrets/"):
        name = Path(rel).name
        if name == ".gitkeep":
            return False
        if name.endswith(ALLOWED_SECRET_EXAMPLE_SUFFIXES):
            return False
        return True
    if rel.startswith(".env.") and rel != ".env.example":
        return True
    return False


def load_gitignore_patterns(root: str | Path) -> set[str]:
    path = Path(root) / ".gitignore"
    if not path.exists():
        return set()
    return {line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip() and not line.strip().startswith("#")}


def validate_gitignore_secret_policy(root: str | Path) -> tuple[bool, List[SecretPolicyFinding]]:
    root_path = Path(root)
    patterns = load_gitignore_patterns(root_path)
    findings: list[SecretPolicyFinding] = []
    for pattern in REQUIRED_GITIGNORE_PATTERNS:
        if pattern not in patterns:
            findings.append(SecretPolicyFinding(
                path=".gitignore",
                kind="missing_gitignore_pattern",
                severity="error",
                key=pattern,
                message="Required local-only secret/override ignore pattern is missing.",
            ))
    return len(findings) == 0, findings


def _iter_scan_files(root: Path) -> Iterable[Path]:
    # Step194 scans runtime configuration and local-secret surfaces, not historical
    # reports/tests that intentionally contain fake tokens or checksum-like values.
    candidate_prefixes = ("config/", "secrets/")
    candidate_exact = {".env.example", ".gitignore"}
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        rel = _rel(path, root)
        name = Path(rel).name
        if rel in candidate_exact:
            yield path
            continue
        if not rel.startswith(candidate_prefixes):
            continue
        if any(rel == excluded or rel.startswith(excluded + "/") for excluded in SCAN_DIR_EXCLUDES):
            continue
        if name.startswith("STEP") or rel.startswith("tests/"):
            continue
        if path.suffix.lower() in {".zip", ".png", ".jpg", ".jpeg", ".webp", ".pdf", ".docx", ".xlsx"}:
            continue
        if path.suffix.lower() in {".txt", ".json", ".yaml", ".yml", ".env", ".example"} or name.startswith(".env"):
            yield path


def _scan_env_like_text(rel: str, text: str) -> List[SecretPolicyFinding]:
    findings: list[SecretPolicyFinding] = []
    assign_pattern = re.compile(r"^\s*([A-Z0-9_]*(?:KEY|SECRET|TOKEN|MNEMONIC|SEED|PASSWORD|CHAT_ID)[A-Z0-9_]*)\s*=\s*(.*)\s*$")
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        match = assign_pattern.match(line)
        if not match:
            continue
        key, value = match.group(1), match.group(2).strip()
        if not _is_secret_key_name(key):
            continue
        if _is_placeholder(value):
            continue
        findings.append(SecretPolicyFinding(
            path=rel,
            kind="non_placeholder_secret_assignment",
            severity="error",
            key=key,
            redacted_value=_redact(value),
            message="Secret-like env assignment contains a non-placeholder value.",
        ))
    return findings


def _scan_structured_secret_values(rel: str, payload: object, prefix: str = "") -> List[SecretPolicyFinding]:
    findings: list[SecretPolicyFinding] = []
    if isinstance(payload, Mapping):
        for key, value in payload.items():
            key_text = str(key)
            next_prefix = f"{prefix}.{key_text}" if prefix else key_text
            if _is_secret_key_name(next_prefix):
                if not _is_placeholder(value):
                    findings.append(SecretPolicyFinding(
                        path=rel,
                        kind="non_placeholder_structured_secret",
                        severity="error",
                        key=next_prefix,
                        redacted_value=_redact(value),
                        message="Structured config contains a non-placeholder secret-like value.",
                    ))
            findings.extend(_scan_structured_secret_values(rel, value, next_prefix))
    elif isinstance(payload, list):
        for idx, item in enumerate(payload):
            findings.extend(_scan_structured_secret_values(rel, item, f"{prefix}[{idx}]"))
    return findings


def scan_for_secret_values(root: str | Path) -> tuple[int, List[SecretPolicyFinding]]:
    root_path = Path(root)
    findings: list[SecretPolicyFinding] = []
    files_scanned = 0
    for path in _iter_scan_files(root_path):
        rel = _rel(path, root_path)
        files_scanned += 1
        text = _read_text(path)
        if path.name.endswith((".env", ".env.example")) or path.name.startswith(".env"):
            findings.extend(_scan_env_like_text(rel, text))
        if path.suffix.lower() in {".json", ".yaml", ".yml"}:
            try:
                payload = json.loads(text) if path.suffix.lower() == ".json" else yaml.safe_load(text)
            except Exception:
                payload = None
            if payload is not None:
                findings.extend(_scan_structured_secret_values(rel, payload))
        for pattern in SENSITIVE_VALUE_PATTERNS:
            for match in pattern.finditer(text):
                value = match.group(0)
                if _is_placeholder(value):
                    continue
                # Example service-account private key placeholders contain a marker and are ignored above.
                if rel.endswith(".example.json") and "REPLACE_ME" in text:
                    continue
                findings.append(SecretPolicyFinding(
                    path=rel,
                    kind="sensitive_value_pattern",
                    severity="error",
                    redacted_value=_redact(value),
                    message="File contains a value matching a sensitive secret pattern.",
                ))
    return files_scanned, findings


def find_local_only_files(root: str | Path) -> List[str]:
    root_path = Path(root)
    detected: list[str] = []
    for path in root_path.rglob("*"):
        if path.is_file():
            rel = _rel(path, root_path)
            if _is_local_only_rel(rel):
                detected.append(rel)
    return sorted(set(detected))


def inspect_release_zip_for_secrets(zip_path: str | Path) -> tuple[List[str], List[str]]:
    path = Path(zip_path)
    if not path.exists():
        return [], []
    local_only: list[str] = []
    forbidden: list[str] = []
    with zipfile.ZipFile(path, "r") as zf:
        names = [name for name in zf.namelist() if not name.endswith("/")]
    stripped: list[str] = []
    for name in names:
        parts = Path(name).parts
        stripped.append("/".join(parts[1:]) if len(parts) > 1 else name)
    for rel in stripped:
        if _is_local_only_rel(rel):
            local_only.append(rel)
        if rel in FORBIDDEN_RELEASE_PATHS or rel.startswith("secrets/"):
            # Release profile intentionally keeps secrets/ out entirely, including examples.
            forbidden.append(rel)
    return sorted(set(local_only)), sorted(set(forbidden))


def validate_local_override_example(root: str | Path) -> tuple[bool, List[SecretPolicyFinding]]:
    root_path = Path(root)
    path = root_path / "config" / "local_overrides.example.yaml"
    findings: list[SecretPolicyFinding] = []
    if not path.exists():
        findings.append(SecretPolicyFinding(
            path="config/local_overrides.example.yaml",
            kind="missing_local_override_example",
            severity="error",
            message="Local override example file is required, but actual local override file must remain excluded.",
        ))
        return False, findings
    try:
        payload = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except Exception as exc:
        findings.append(SecretPolicyFinding(
            path="config/local_overrides.example.yaml",
            kind="invalid_yaml",
            severity="error",
            message=f"Local override example is not valid YAML: {exc}",
        ))
        return False, findings
    unsafe_checks = {
        "trading.allow_live_orders": False,
        "hot_path.allow_live_execution": False,
        "telegram.enabled": False,
        "incident_response.recovery_auto_execute": False,
    }
    for dotted, expected in unsafe_checks.items():
        current: object = payload
        for part in dotted.split("."):
            if not isinstance(current, Mapping) or part not in current:
                findings.append(SecretPolicyFinding(
                    path="config/local_overrides.example.yaml",
                    kind="missing_safe_override_default",
                    severity="error",
                    key=dotted,
                    message="Safe local override default is missing.",
                ))
                current = None
                break
            current = current[part]
        if current is not None and current is not expected:
            findings.append(SecretPolicyFinding(
                path="config/local_overrides.example.yaml",
                kind="unsafe_local_override_default",
                severity="error",
                key=dotted,
                redacted_value=str(current),
                message="Local override example must not enable live or auto mutation behavior.",
            ))
    return len(findings) == 0, findings


def validate_secrets_policy(root: str | Path, *, release_zip: str | Path | None = None) -> SecretsPolicyValidationResult:
    root_path = Path(root).resolve()
    findings: list[SecretPolicyFinding] = []

    gitignore_safe, gitignore_findings = validate_gitignore_secret_policy(root_path)
    findings.extend(gitignore_findings)

    local_override_safe, local_override_findings = validate_local_override_example(root_path)
    findings.extend(local_override_findings)

    files_scanned, secret_findings = scan_for_secret_values(root_path)
    findings.extend(secret_findings)

    local_only_files = find_local_only_files(root_path)

    release_zip_checked = release_zip is not None and Path(release_zip).exists()
    local_only_in_release: list[str] = []
    forbidden_in_release: list[str] = []
    if release_zip_checked:
        local_only_in_release, forbidden_in_release = inspect_release_zip_for_secrets(release_zip)  # type: ignore[arg-type]
        for rel in forbidden_in_release:
            findings.append(SecretPolicyFinding(
                path=rel,
                kind="release_secret_file_leak",
                severity="error",
                message="Release ZIP contains a forbidden local-only secret/credential path.",
            ))

    env_example_findings = [f for f in findings if f.path == ".env.example" and f.severity == "error"]
    leaked_secret_count = sum(1 for f in findings if f.kind in {
        "non_placeholder_secret_assignment",
        "non_placeholder_structured_secret",
        "sensitive_value_pattern",
        "release_secret_file_leak",
    })
    safe = gitignore_safe and local_override_safe and not env_example_findings and leaked_secret_count == 0
    if release_zip_checked:
        safe = safe and not local_only_in_release and not forbidden_in_release

    return SecretsPolicyValidationResult(
        status="STEP194_SECRETS_POLICY_VALIDATION_OK" if safe else "STEP194_SECRETS_POLICY_VALIDATION_FAILED",
        root=root_path.as_posix(),
        gitignore_safe=gitignore_safe,
        env_example_safe=not env_example_findings,
        local_override_policy_safe=local_override_safe,
        release_zip_safe=(not local_only_in_release and not forbidden_in_release) if release_zip_checked else True,
        required_gitignore_patterns_present=gitignore_safe,
        local_only_files_detected=local_only_files,
        local_only_files_in_release=local_only_in_release,
        forbidden_secret_files_in_release=forbidden_in_release,
        secret_value_findings_count=len(secret_findings),
        leaked_secret_count=leaked_secret_count,
        finding_count=len(findings),
        findings=[f.to_dict() for f in findings],
        files_scanned=files_scanned,
        release_zip_checked=release_zip_checked,
    )


def write_secrets_policy_result(result: SecretsPolicyValidationResult, output_path: str | Path) -> Path:
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
    return path
