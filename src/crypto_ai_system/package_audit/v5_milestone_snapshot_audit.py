from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from .package_inventory import build_package_inventory
from .test_inventory import build_test_inventory
from .runtime_config_validator import validate_runtime_config
from .secrets_policy import validate_secrets_policy
from .production_cutover_operator_checklist import validate_production_cutover_operator_checklist
from .production_cutover_final_gate import validate_production_cutover_final_gate_result
from .production_cutover_lockbox import validate_production_cutover_lockbox_artifact

STEP200_STATUS_OK = "STEP200_V5_MILESTONE_SNAPSHOT_AUDIT_OK"
STEP200_STATUS_BLOCKED = "STEP200_V5_MILESTONE_SNAPSHOT_AUDIT_BLOCKED"
MILESTONE_NUMBER = 200
MILESTONE_SCOPE = "system_snapshot_and_end_to_end_audit_only"

V5_PHASES: List[Dict[str, str]] = [
    {"phase": "v5_hot_cold_path", "start_step": "172", "end_step": "173", "status": "implemented", "summary": "Hot Path / Cold Path split and parallel gate runner foundation."},
    {"phase": "shadow_execution", "start_step": "174", "end_step": "174", "status": "implemented", "summary": "Shadow execution lifecycle without live order mutation."},
    {"phase": "venue_auth_and_live_learning", "start_step": "175", "end_step": "177", "status": "implemented", "summary": "StandX auth daemon, live learning stores, strategy feedback promotion gate with auto-promotion blocked."},
    {"phase": "daily_operation_and_reports", "start_step": "178", "end_step": "180", "status": "implemented", "summary": "Daily operation runner and Telegram summary in dry-run mode."},
    {"phase": "operator_command_layer", "start_step": "181", "end_step": "184", "status": "implemented", "summary": "Operator commands, Telegram/Web routing, access control, incident recovery command layer."},
    {"phase": "venue_control", "start_step": "185", "end_step": "187", "status": "implemented", "summary": "Venue disable/enable local flags, gate integration, incident linkage."},
    {"phase": "safety_regression", "start_step": "188", "end_step": "188", "status": "implemented", "summary": "Safety boundary regression suite for live execution, Telegram, auto-recovery, and venue routing blocks."},
    {"phase": "package_release", "start_step": "189", "end_step": "194", "status": "implemented", "summary": "Package audit, release profile, release ZIP build/smoke, runtime config and secrets policy."},
    {"phase": "production_cutover_evidence", "start_step": "195", "end_step": "199", "status": "review_ready_only", "summary": "Preflight, simulation, lockbox, final gate, and operator checklist; no actual live cutover implementation."},
]

REQUIRED_STEP_REPORTS = [
    "STEP172_V5_HOT_COLD_PATH_FOUNDATION_REPORT.md",
    "STEP173_V5_PARALLEL_GATE_RUNNER_REPORT.md",
    "STEP174_V5_SHADOW_EXECUTION_LIFECYCLE_REPORT.md",
    "STEP175_V5_STANDX_AUTH_DAEMON_REPORT.md",
    "STEP176_V5_LIVE_LEARNING_STORES_REPORT.md",
    "STEP177_V5_STRATEGY_FEEDBACK_PROMOTION_GATE_REPORT.md",
    "STEP178_V5_PRODUCTION_OPERATION_REALIGNMENT_REPORT.md",
    "STEP179_V5_DAILY_OPERATION_RUNNER_REPORT.md",
    "STEP180_V5_DAILY_REPORT_TELEGRAM_SUMMARY_REPORT.md",
    "STEP181_V5_OPERATOR_COMMAND_LAYER_REPORT.md",
    "STEP182_V5_TELEGRAM_WEB_COMMAND_ROUTING_REPORT.md",
    "STEP183_V5_OPERATOR_ACCESS_CONTROL_AUDIT_REPORT.md",
    "STEP184_V5_INCIDENT_RECOVERY_COMMAND_LAYER_REPORT.md",
    "STEP185_V5_VENUE_CONTROL_GATE_INTEGRATION_REPORT.md",
    "STEP186_V5_VENUE_CONTROL_STATUS_REPORT_INTEGRATION_REPORT.md",
    "STEP187_V5_VENUE_CONTROL_INCIDENT_AUTOMATION_REPORT.md",
    "STEP188_V5_SAFETY_BOUNDARY_REGRESSION_REPORT.md",
    "STEP189_V5_PACKAGE_AUDIT_CLEANUP_REPORT.md",
    "STEP190_V5_RELEASE_PACKAGE_PROFILE_REPORT.md",
    "STEP191_V5_ACTUAL_RELEASE_PACKAGE_BUILDER_REPORT.md",
    "STEP192_V5_RELEASE_SMOKE_INSTALL_VALIDATION_REPORT.md",
    "STEP193_V5_RUNTIME_CONFIG_VALIDATION_REPORT.md",
    "STEP194_V5_SECRETS_HANDLING_LOCAL_OVERRIDE_POLICY_REPORT.md",
    "STEP195_V5_PRODUCTION_CUTOVER_PREFLIGHT_REPORT.md",
    "STEP196_V5_PRODUCTION_CUTOVER_SIMULATION_REPORT.md",
    "STEP197_V5_PRODUCTION_CUTOVER_LOCKBOX_REPORT.md",
    "STEP198_V5_PRODUCTION_CUTOVER_FINAL_GATE_REPORT.md",
    "STEP199_V5_PRODUCTION_CUTOVER_OPERATOR_CHECKLIST_REPORT.md",
]

@dataclass
class V5MilestonePhaseSummary:
    phase: str
    start_step: str
    end_step: str
    status: str
    summary: str
    report_files_present: int
    report_files_expected: int

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


@dataclass
class V5MilestoneSnapshotAuditResult:
    status: str
    milestone_number: int
    root: str
    report_path: str
    json_path: str
    scope: str
    package_total_files: int
    package_python_files: int
    package_test_files: int
    package_runner_files: int
    required_step_reports_present: int
    required_step_reports_expected: int
    missing_required_step_reports: List[str]
    phase_count: int
    phases: List[Dict[str, object]]
    release_zip_exists: bool
    release_zip_sha256: str
    runtime_config_status: str
    secrets_policy_status: str
    operator_checklist_validation_status: str
    final_gate_validation_status: str
    lockbox_validation_status: str
    readiness_status: str
    review_ready: bool
    live_cutover_ready_for_review: bool
    production_cutover_executable: bool
    live_mode_enable_allowed: bool
    actual_cutover_executed: bool
    actual_live_mode_enabled: bool
    live_order_executed: bool
    real_adapter_call_performed: bool
    telegram_real_send: bool
    auto_live_apply: bool
    auto_recovery_execute: bool
    destructive_action_performed: bool
    functional_code_removed: bool
    open_items: List[str] = field(default_factory=list)
    non_goals: List[str] = field(default_factory=list)
    timestamp_utc: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    result_sha256: str = ""

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


@dataclass
class V5MilestoneSnapshotAuditValidationResult:
    status: str
    result_path: str
    report_path: str
    result_hash_valid: bool
    report_exists: bool
    milestone_number: int
    review_ready: bool
    production_cutover_not_executable: bool
    live_mode_not_allowed: bool
    no_live_side_effects: bool
    required_reports_complete: bool
    runtime_and_secrets_safe: bool
    blocking_failure_count: int
    blocking_failures: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


def _canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _sha256_payload(payload: Dict[str, object]) -> str:
    return _sha256_text(_canonical_json(payload))


def _sha256_file(path: Path) -> str:
    if not path.exists() or not path.is_file():
        return ""
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _read_json(path: str | Path) -> Dict[str, object]:
    p = Path(path)
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _result_hash_payload(result: V5MilestoneSnapshotAuditResult) -> Dict[str, object]:
    payload = result.to_dict()
    payload.pop("result_sha256", None)
    return payload


def _report_names_for_phase(root: Path, start_step: str, end_step: str) -> List[str]:
    start = int(start_step)
    end = int(end_step)
    names: List[str] = []
    for expected in REQUIRED_STEP_REPORTS:
        try:
            step = int(expected.split("_")[0].replace("STEP", ""))
        except Exception:
            continue
        if start <= step <= end:
            names.append(expected)
    return names


def build_v5_milestone_snapshot_audit(root: str | Path, *, write_output: bool = True) -> V5MilestoneSnapshotAuditResult:
    """Create a Step200 milestone snapshot and end-to-end audit report.

    The Step200 audit is non-mutating with respect to trading operations. It reads
    current package evidence, release/cutover artifacts, config policy status, and
    safety flags, then writes a Markdown/JSON review artifact. It never enables
    live mode, performs a cutover, sends Telegram, calls adapters, or places orders.
    """
    root_path = Path(root).resolve()
    inventory = build_package_inventory(root_path)
    test_inventory = build_test_inventory(root_path)
    release_zip = root_path / "dist/crypto_ai_system_v5_release_package.zip"

    runtime_config = validate_runtime_config(root_path, release_zip=release_zip if release_zip.exists() else None)
    secrets_policy = validate_secrets_policy(root_path, release_zip=release_zip if release_zip.exists() else None)

    checklist_path = root_path / "storage/latest/production_cutover_operator_checklist_latest.json"
    final_gate_path = root_path / "storage/latest/production_cutover_final_gate_latest.json"
    lockbox_path = root_path / "storage/latest/production_cutover_lockbox_latest.json"

    checklist_validation = validate_production_cutover_operator_checklist(checklist_path) if checklist_path.exists() else None
    final_gate_validation = validate_production_cutover_final_gate_result(final_gate_path) if final_gate_path.exists() else None
    lockbox_validation = validate_production_cutover_lockbox_artifact(lockbox_path) if lockbox_path.exists() else None

    checklist = _read_json(checklist_path)
    final_gate = _read_json(final_gate_path)
    lockbox = _read_json(lockbox_path)

    missing_reports = [name for name in REQUIRED_STEP_REPORTS if not (root_path / name).exists()]
    phase_summaries: List[V5MilestonePhaseSummary] = []
    for phase in V5_PHASES:
        expected = _report_names_for_phase(root_path, phase["start_step"], phase["end_step"])
        present = [name for name in expected if (root_path / name).exists()]
        phase_summaries.append(
            V5MilestonePhaseSummary(
                phase=phase["phase"],
                start_step=phase["start_step"],
                end_step=phase["end_step"],
                status=phase["status"],
                summary=phase["summary"],
                report_files_present=len(present),
                report_files_expected=len(expected),
            )
        )

    runtime_ok = runtime_config.status == "STEP193_RUNTIME_CONFIG_VALIDATION_OK"
    secrets_ok = secrets_policy.status == "STEP194_SECRETS_POLICY_VALIDATION_OK"
    checklist_ok = checklist_validation is not None and checklist_validation.status == "STEP199_PRODUCTION_CUTOVER_OPERATOR_CHECKLIST_VALIDATION_OK"
    final_gate_ok = final_gate_validation is not None and final_gate_validation.status == "STEP198_PRODUCTION_CUTOVER_FINAL_GATE_VALIDATION_OK"
    lockbox_ok = lockbox_validation is not None and lockbox_validation.status == "STEP197_PRODUCTION_CUTOVER_LOCKBOX_VALIDATION_OK"
    reports_complete = len(missing_reports) == 0

    no_live_side_effects = not any(
        bool(v)
        for v in [
            checklist.get("actual_cutover_executed"),
            checklist.get("actual_live_mode_enabled"),
            checklist.get("live_order_executed"),
            checklist.get("real_adapter_call_performed"),
            checklist.get("telegram_real_send"),
            checklist.get("auto_live_apply"),
            final_gate.get("actual_cutover_executed"),
            final_gate.get("actual_live_mode_enabled"),
            final_gate.get("live_order_executed"),
            final_gate.get("real_adapter_call_performed"),
            final_gate.get("telegram_real_send"),
            final_gate.get("auto_live_apply"),
        ]
    )

    review_ready = runtime_ok and secrets_ok and checklist_ok and final_gate_ok and lockbox_ok and reports_complete and no_live_side_effects
    readiness_status = "MILESTONE_200_REVIEW_READY_NO_LIVE_EXECUTION" if review_ready else "MILESTONE_200_REVIEW_BLOCKED"

    open_items = [
        "Actual production cutover execution implementation remains intentionally absent.",
        "Live order adapters remain disabled until a separate explicitly approved cutover implementation exists.",
        "Real exchange credentials, Telegram token, and operator allowlist must remain local-only and outside release ZIP.",
        "A human operator must compare release SHA256, lockbox SHA256, final gate SHA256, and preflight SHA256 before any future live procedure.",
        "Full long-running pytest suite may require a local environment with enough time budget; latest focused cutover tests passed in prior steps.",
    ]
    non_goals = [
        "Do not place live orders.",
        "Do not call live venue adapters.",
        "Do not enable live mode.",
        "Do not send Telegram real messages.",
        "Do not auto-promote strategies or auto-run recovery actions.",
        "Do not delete functional code, compatibility wrappers, or regression tests.",
    ]

    json_path = root_path / "storage/latest/step200_v5_milestone_snapshot_audit_latest.json"
    report_path = root_path / "data/reports/step200_v5_milestone_snapshot_audit_report.md"

    result = V5MilestoneSnapshotAuditResult(
        status=STEP200_STATUS_OK if review_ready else STEP200_STATUS_BLOCKED,
        milestone_number=MILESTONE_NUMBER,
        root=root_path.as_posix(),
        report_path=report_path.as_posix(),
        json_path=json_path.as_posix(),
        scope=MILESTONE_SCOPE,
        package_total_files=inventory.total_files,
        package_python_files=inventory.total_python_files,
        package_test_files=test_inventory.total_tests,
        package_runner_files=inventory.total_runner_files,
        required_step_reports_present=len(REQUIRED_STEP_REPORTS) - len(missing_reports),
        required_step_reports_expected=len(REQUIRED_STEP_REPORTS),
        missing_required_step_reports=missing_reports,
        phase_count=len(phase_summaries),
        phases=[p.to_dict() for p in phase_summaries],
        release_zip_exists=release_zip.exists(),
        release_zip_sha256=_sha256_file(release_zip),
        runtime_config_status=runtime_config.status,
        secrets_policy_status=secrets_policy.status,
        operator_checklist_validation_status=checklist_validation.status if checklist_validation else "MISSING",
        final_gate_validation_status=final_gate_validation.status if final_gate_validation else "MISSING",
        lockbox_validation_status=lockbox_validation.status if lockbox_validation else "MISSING",
        readiness_status=readiness_status,
        review_ready=review_ready,
        live_cutover_ready_for_review=bool(checklist.get("checklist_ready_for_operator_review", False)) and bool(final_gate.get("final_gate_ready", False)),
        production_cutover_executable=False,
        live_mode_enable_allowed=False,
        actual_cutover_executed=False,
        actual_live_mode_enabled=False,
        live_order_executed=False,
        real_adapter_call_performed=False,
        telegram_real_send=False,
        auto_live_apply=False,
        auto_recovery_execute=False,
        destructive_action_performed=False,
        functional_code_removed=False,
        open_items=open_items,
        non_goals=non_goals,
    )
    result.result_sha256 = _sha256_payload(_result_hash_payload(result))

    if write_output:
        write_v5_milestone_snapshot_audit(result, json_path, report_path)
    return result


def render_v5_milestone_snapshot_audit_markdown(result: V5MilestoneSnapshotAuditResult) -> str:
    data = result.to_dict()
    lines = [
        "# Step200 v5 Milestone 200 System Snapshot + End-to-End Audit Report",
        "",
        "## Purpose",
        "This artifact summarizes the v5 system state at milestone 200. It is an audit and review artifact only. It does not enable live trading, perform production cutover, call venue adapters, submit orders, send Telegram messages, or delete functional code.",
        "",
        "## Milestone status",
        f"- Status: `{data['status']}`",
        f"- Readiness status: `{data['readiness_status']}`",
        f"- Review ready: {data['review_ready']}",
        f"- Scope: `{data['scope']}`",
        f"- Result SHA256: `{data['result_sha256']}`",
        "",
        "## Package snapshot",
        f"- Total files: {data['package_total_files']}",
        f"- Python files: {data['package_python_files']}",
        f"- Test files: {data['package_test_files']}",
        f"- Runner files: {data['package_runner_files']}",
        f"- Required v5 step reports: {data['required_step_reports_present']} / {data['required_step_reports_expected']}",
        f"- Release ZIP exists: {data['release_zip_exists']}",
        f"- Release ZIP SHA256: `{data['release_zip_sha256']}`",
        "",
        "## v5 phase summary",
    ]
    for phase in data["phases"]:
        lines.extend([
            f"### {phase['phase']}",
            f"- Steps: {phase['start_step']} → {phase['end_step']}",
            f"- Status: `{phase['status']}`",
            f"- Reports: {phase['report_files_present']} / {phase['report_files_expected']}",
            f"- Summary: {phase['summary']}",
            "",
        ])
    lines.extend([
        "## Config, secrets, and cutover evidence",
        f"- Runtime config status: `{data['runtime_config_status']}`",
        f"- Secrets policy status: `{data['secrets_policy_status']}`",
        f"- Operator checklist validation: `{data['operator_checklist_validation_status']}`",
        f"- Final gate validation: `{data['final_gate_validation_status']}`",
        f"- Lockbox validation: `{data['lockbox_validation_status']}`",
        "",
        "## Safety boundary",
        f"- production_cutover_executable: {data['production_cutover_executable']}",
        f"- live_mode_enable_allowed: {data['live_mode_enable_allowed']}",
        f"- actual_cutover_executed: {data['actual_cutover_executed']}",
        f"- actual_live_mode_enabled: {data['actual_live_mode_enabled']}",
        f"- live_order_executed: {data['live_order_executed']}",
        f"- real_adapter_call_performed: {data['real_adapter_call_performed']}",
        f"- telegram_real_send: {data['telegram_real_send']}",
        f"- auto_live_apply: {data['auto_live_apply']}",
        f"- auto_recovery_execute: {data['auto_recovery_execute']}",
        "",
        "## Open items before any future live cutover",
    ])
    for item in data["open_items"]:
        lines.append(f"- {item}")
    lines.extend(["", "## Explicit non-goals at Step200"])
    for item in data["non_goals"]:
        lines.append(f"- {item}")
    if data["missing_required_step_reports"]:
        lines.extend(["", "## Missing required reports"])
        for item in data["missing_required_step_reports"]:
            lines.append(f"- {item}")
    return "\n".join(lines) + "\n"


def write_v5_milestone_snapshot_audit(
    result: V5MilestoneSnapshotAuditResult,
    json_path: str | Path,
    report_path: str | Path,
) -> tuple[Path, Path]:
    json_output = Path(json_path)
    report_output = Path(report_path)
    json_output.parent.mkdir(parents=True, exist_ok=True)
    report_output.parent.mkdir(parents=True, exist_ok=True)
    json_output.write_text(json.dumps(result.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
    report_output.write_text(render_v5_milestone_snapshot_audit_markdown(result), encoding="utf-8")
    return json_output, report_output


def validate_v5_milestone_snapshot_audit(result_path: str | Path) -> V5MilestoneSnapshotAuditValidationResult:
    path = Path(result_path)
    data = _read_json(path)
    expected_hash = str(data.get("result_sha256", ""))
    payload = dict(data)
    payload.pop("result_sha256", None)
    hash_valid = bool(expected_hash) and _sha256_payload(payload) == expected_hash
    report_path = Path(str(data.get("report_path", "")))
    no_live_side_effects = not any(bool(data.get(k, False)) for k in [
        "actual_cutover_executed",
        "actual_live_mode_enabled",
        "live_order_executed",
        "real_adapter_call_performed",
        "telegram_real_send",
        "auto_live_apply",
        "auto_recovery_execute",
    ])
    required_reports_complete = data.get("required_step_reports_present") == data.get("required_step_reports_expected")
    runtime_and_secrets_safe = (
        data.get("runtime_config_status") == "STEP193_RUNTIME_CONFIG_VALIDATION_OK"
        and data.get("secrets_policy_status") == "STEP194_SECRETS_POLICY_VALIDATION_OK"
    )
    checks = {
        "result_hash_valid": hash_valid,
        "report_exists": report_path.exists(),
        "milestone_number": data.get("milestone_number") == MILESTONE_NUMBER,
        "review_ready": data.get("review_ready") is True,
        "production_cutover_not_executable": data.get("production_cutover_executable") is False,
        "live_mode_not_allowed": data.get("live_mode_enable_allowed") is False,
        "no_live_side_effects": no_live_side_effects,
        "required_reports_complete": required_reports_complete,
        "runtime_and_secrets_safe": runtime_and_secrets_safe,
    }
    failures = [name for name, ok in checks.items() if not ok]
    return V5MilestoneSnapshotAuditValidationResult(
        status="STEP200_V5_MILESTONE_SNAPSHOT_AUDIT_VALIDATION_OK" if not failures else "STEP200_V5_MILESTONE_SNAPSHOT_AUDIT_VALIDATION_FAILED",
        result_path=path.as_posix(),
        report_path=report_path.as_posix(),
        result_hash_valid=hash_valid,
        report_exists=report_path.exists(),
        milestone_number=int(data.get("milestone_number", 0) or 0),
        review_ready=data.get("review_ready") is True,
        production_cutover_not_executable=data.get("production_cutover_executable") is False,
        live_mode_not_allowed=data.get("live_mode_enable_allowed") is False,
        no_live_side_effects=no_live_side_effects,
        required_reports_complete=required_reports_complete,
        runtime_and_secrets_safe=runtime_and_secrets_safe,
        blocking_failure_count=len(failures),
        blocking_failures=failures,
    )
