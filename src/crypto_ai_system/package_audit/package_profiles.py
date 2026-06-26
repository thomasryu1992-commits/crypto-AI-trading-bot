from __future__ import annotations

from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Dict, Iterable, List, Literal

ProfileName = Literal["developer", "release", "audit"]

CACHE_NAMES = {"__pycache__", ".pytest_cache", ".DS_Store"}
CACHE_SUFFIXES = {".pyc", ".pyo"}
RUNTIME_ARTIFACT_PREFIXES = (
    "data/events/",
    "data/reports/",
    "data/telegram/",
    "data/feedback/",
    "data/stores/",
    "storage/latest/",
    "storage/logs/",
)
REPORT_PREFIXES = ("STEP",)
REPORT_SUFFIXES = ("_REPORT.md", "_BUILD_VALIDATION.json")
LEGACY_VALIDATION_FILES = (
    "MERGE_MANIFEST_STEP1_157E.json",
    "MERGE_VALIDATION_SUMMARY_STEP1_157E.json",
    "STABLE_PACKAGE_MANIFEST.json",
    "STEP158_CHANGE_MANIFEST.json",
)

RELEASE_FORBIDDEN_LOCAL_SECRET_PATHS = {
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
}
RELEASE_FORBIDDEN_LOCAL_SECRET_PREFIXES = (
    "secrets/",
)

RELEASE_ALWAYS_KEEP_TOP_LEVEL = {
    "README.md",
    "CRYPTO_AI_SYSTEM_MASTER_CONTEXT.md",
    ".env.example",
    "requirements.txt",
    "pytest.ini",
}
RELEASE_KEEP_DIRS = (
    "src/",
    "config/",
    "scripts/",
    "analysis/",
    "auth/",
    "bridge/",
    "builders/",
    "collectors/",
    "core/",
    "data_collector_bot/",
    "data_health/",
    "events/",
    "execution/",
    "feedback/",
    "forward_test/",
    "integrations/",
    "knowledge_base/",
    "knowledge_engine/",
    "notify/",
    "operator_commands/",
    "ops/",
    "research/",
    "research_bot/",
    "risk/",
    "runtime/",
    "safety/",
    "scheduler/",
    "storage_layer/",
    "stores/",
    "system_guard/",
    "testnet/",
    "trading/",
    "trading_bot/",
    "venue/",
    "web/",
    "workers/",
)
RELEASE_KEEP_RUNNERS = {
    "run_step179_v5_daily_operation.py",
    "run_step180_v5_daily_report_telegram_validation.py",
    "run_step188_v5_safety_boundary_regression.py",
    "run_step189_v5_package_audit_cleanup.py",
    "run_step190_v5_release_package_profile.py",
    "run_step193_v5_runtime_config_validation.py",
    "run_step194_v5_secrets_policy_validation.py",
    "run_step195_v5_production_cutover_preflight.py",
    "run_trading_cycle.py",
    "run_additional_data_collector.py",
}


@dataclass
class FileProfileDecision:
    path: str
    include: bool
    reason: str

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


@dataclass
class PackageProfileManifest:
    profile: str
    root: str
    included_count: int
    excluded_count: int
    included_files: List[str]
    excluded_files: List[Dict[str, object]]
    required_paths_present: Dict[str, bool]
    notes: List[str]
    live_order_executed: bool = False
    real_adapter_call_performed: bool = False
    telegram_real_send: bool = False

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


def _rel(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()


def _is_cache_or_os_file(path: Path) -> bool:
    return any(part in CACHE_NAMES for part in path.parts) or path.suffix in CACHE_SUFFIXES


def _is_step_report_or_validation(rel: str) -> bool:
    name = Path(rel).name
    return (name.startswith("STEP") and name.endswith(REPORT_SUFFIXES)) or name in LEGACY_VALIDATION_FILES


def _is_runtime_artifact(rel: str) -> bool:
    return rel.startswith(RUNTIME_ARTIFACT_PREFIXES)


def _is_test_file(rel: str) -> bool:
    # Only real test assets are excluded. Runtime modules such as
    # src/crypto_ai_system/package_audit/test_inventory.py must remain importable.
    return rel.startswith("tests/") or ("/" not in rel and Path(rel).name.startswith("test_"))


def _release_include(rel: str, path: Path) -> FileProfileDecision:
    name = Path(rel).name
    if _is_cache_or_os_file(path):
        return FileProfileDecision(rel, False, "cache_or_os_metadata")
    if rel in RELEASE_FORBIDDEN_LOCAL_SECRET_PATHS or any(rel.startswith(prefix) for prefix in RELEASE_FORBIDDEN_LOCAL_SECRET_PREFIXES):
        return FileProfileDecision(rel, False, "local_secret_or_override_excluded_from_release_profile")
    if _is_runtime_artifact(rel):
        return FileProfileDecision(rel, False, "runtime_artifact_pruned_from_release")
    if _is_test_file(rel):
        return FileProfileDecision(rel, False, "tests_excluded_from_release_profile")
    if _is_step_report_or_validation(rel):
        return FileProfileDecision(rel, False, "step_report_or_validation_excluded_from_release_profile")
    if rel in RELEASE_ALWAYS_KEEP_TOP_LEVEL:
        return FileProfileDecision(rel, True, "required_top_level_runtime_file")
    if name in RELEASE_KEEP_RUNNERS:
        return FileProfileDecision(rel, True, "approved_runtime_runner")
    if rel.startswith(RELEASE_KEEP_DIRS):
        return FileProfileDecision(rel, True, "runtime_code_or_config")
    if name.endswith((".py", ".yaml", ".yml", ".json", ".md", ".txt")) and not _is_step_report_or_validation(rel):
        # Root helper scripts are kept only when they are not tests/reports/runtime artifacts.
        if "/" not in rel and (name.startswith("run_") or name.startswith("build_") or name.startswith("check_")):
            return FileProfileDecision(rel, True, "root_runtime_helper")
    return FileProfileDecision(rel, False, "not_required_for_release_profile")


def classify_file_for_profile(root: str | Path, file_path: str | Path, profile: ProfileName) -> FileProfileDecision:
    root_path = Path(root).resolve()
    path = Path(file_path).resolve()
    rel = _rel(path, root_path)
    if profile == "release":
        return _release_include(rel, path)
    if profile == "developer":
        if _is_cache_or_os_file(path):
            return FileProfileDecision(rel, False, "cache_or_os_metadata")
        return FileProfileDecision(rel, True, "developer_profile_preserves_all_functional_assets")
    if profile == "audit":
        if _is_cache_or_os_file(path):
            return FileProfileDecision(rel, False, "cache_or_os_metadata")
        return FileProfileDecision(rel, True, "audit_profile_preserves_evidence_and_reports")
    raise ValueError(f"Unsupported profile: {profile}")


def build_package_profile_manifest(root: str | Path, profile: ProfileName) -> PackageProfileManifest:
    root_path = Path(root).resolve()
    files = sorted(p for p in root_path.rglob("*") if p.is_file())
    decisions = [classify_file_for_profile(root_path, p, profile) for p in files]
    included = sorted(d.path for d in decisions if d.include)
    excluded = [d.to_dict() for d in decisions if not d.include]
    required_paths = {
        "src/crypto_ai_system": (root_path / "src/crypto_ai_system").exists(),
        "config": (root_path / "config").exists(),
        "README.md": (root_path / "README.md").exists(),
        ".env.example": (root_path / ".env.example").exists(),
        "requirements.txt": (root_path / "requirements.txt").exists(),
        "tests": (root_path / "tests").exists(),
    }
    notes = [
        f"Profile={profile}",
        "Developer and audit profiles preserve functional modules and compatibility wrappers.",
        "Release profile excludes runtime artifacts, tests, validation outputs, and step reports.",
        "This manifest is dry-run only; it does not delete files from the source package.",
    ]
    return PackageProfileManifest(
        profile=profile,
        root=root_path.as_posix(),
        included_count=len(included),
        excluded_count=len(excluded),
        included_files=included,
        excluded_files=excluded,
        required_paths_present=required_paths,
        notes=notes,
    )


def build_all_package_profiles(root: str | Path) -> Dict[str, Dict[str, object]]:
    return {
        profile: build_package_profile_manifest(root, profile).to_dict()
        for profile in ("developer", "release", "audit")
    }


def assert_release_profile_is_safe(root: str | Path) -> None:
    manifest = build_package_profile_manifest(root, "release")
    included = set(manifest.included_files)
    if not any(p.startswith("src/crypto_ai_system/") for p in included):
        raise AssertionError("Release profile must include canonical src/crypto_ai_system modules.")
    if not manifest.required_paths_present.get("README.md"):
        raise AssertionError("Release profile root must contain README.md.")
    if any(p.startswith("tests/") for p in included):
        raise AssertionError("Release profile must not include tests/ files.")
    if any(_is_runtime_artifact(p) for p in included):
        raise AssertionError("Release profile must not include runtime artifacts.")
    if any(_is_step_report_or_validation(p) for p in included):
        raise AssertionError("Release profile must not include step reports or validation JSON.")
