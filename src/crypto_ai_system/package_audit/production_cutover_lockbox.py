from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from .production_cutover_preflight import DEFAULT_CUTOVER_CONFIRMATION_PHRASE
from .production_cutover_simulation import ProductionCutoverSimulationResult, run_production_cutover_simulation
from .release_package_builder import build_profile_zip

DEFAULT_LOCKBOX_ACKNOWLEDGEMENT_STATEMENT = "I_ACKNOWLEDGE_PRODUCTION_CUTOVER_RISK"
DEFAULT_LOCKBOX_APPROVAL_SCOPE = "simulation_ready_only"


@dataclass
class ProductionCutoverLockboxArtifact:
    status: str
    approval_id: str
    approval_scope: str
    root: str
    operator_id: str
    operator_role: str
    approved_at_utc: str
    acknowledgement_statement: str
    acknowledgement_statement_matched: bool
    confirmation_phrase_matched: bool
    confirmation_phrase_sha256: str
    release_package_path: str
    release_package_sha256: str
    release_package_size_bytes: int
    release_package_manifest: Dict[str, object]
    preflight_status: str
    preflight_cutover_allowed: bool
    preflight_result_sha256: str
    simulation_status: str
    simulation_ready: bool
    lockbox_only: bool = True
    actual_cutover_executed: bool = False
    actual_live_mode_enabled: bool = False
    destructive_action_performed: bool = False
    functional_code_removed: bool = False
    live_order_executed: bool = False
    real_adapter_call_performed: bool = False
    telegram_real_send: bool = False
    auto_live_apply: bool = False
    auto_recovery_execute: bool = False
    blocking_reasons: List[str] = field(default_factory=list)
    artifact_sha256: str = ""

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


@dataclass
class ProductionCutoverLockboxValidationResult:
    status: str
    artifact_path: str
    artifact_hash_valid: bool
    release_package_hash_present: bool
    preflight_hash_present: bool
    approval_identity_present: bool
    confirmation_phrase_not_stored_raw: bool
    cutover_not_executed: bool
    live_mode_not_enabled: bool
    live_order_executed: bool = False
    real_adapter_call_performed: bool = False
    telegram_real_send: bool = False
    auto_live_apply: bool = False
    blocking_failure_count: int = 0
    blocking_failures: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


def _canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _sha256_payload(payload: Dict[str, object]) -> str:
    return _sha256_text(_canonical_json(payload))


def _artifact_hash_payload(artifact: ProductionCutoverLockboxArtifact) -> Dict[str, object]:
    payload = artifact.to_dict()
    payload.pop("artifact_sha256", None)
    return payload


def _derive_approval_id(payload: Dict[str, object]) -> str:
    return _sha256_payload(payload)[:24]


def _release_manifest_from_build(build_result: Any) -> Dict[str, object]:
    return {
        "status": getattr(build_result, "status", "UNKNOWN"),
        "profile": getattr(build_result, "profile", "release"),
        "zip_file_count": getattr(build_result, "zip_file_count", 0),
        "excluded_tests": getattr(build_result, "excluded_tests", True),
        "excluded_runtime_artifacts": getattr(build_result, "excluded_runtime_artifacts", True),
        "functional_code_removed": getattr(build_result, "functional_code_removed", False),
        "destructive_action_performed": getattr(build_result, "destructive_action_performed", False),
    }


def create_production_cutover_lockbox_artifact(
    root: str | Path,
    *,
    operator_id: str,
    operator_role: str = "admin",
    acknowledgement_statement: str = DEFAULT_LOCKBOX_ACKNOWLEDGEMENT_STATEMENT,
    confirmation_phrase: str = DEFAULT_CUTOVER_CONFIRMATION_PHRASE,
    approval_scope: str = DEFAULT_LOCKBOX_APPROVAL_SCOPE,
    simulation_result: ProductionCutoverSimulationResult | None = None,
    release_zip: str | Path | None = None,
    write_output: bool = True,
) -> ProductionCutoverLockboxArtifact:
    """Create a manual approval lockbox artifact without applying cutover.

    The artifact binds a human/operator identity, acknowledgement statement,
    confirmation phrase hash, production-preflight result hash, and release ZIP
    hash into one tamper-evident JSON object. It intentionally does not enable
    live mode and does not execute any order or adapter call.
    """
    root_path = Path(root).resolve()
    release_zip_path = Path(release_zip).resolve() if release_zip else root_path / "dist" / "step197_lockbox_release_package.zip"
    build_result = build_profile_zip(root_path, release_zip_path, profile="release", release_root_dir="crypto_ai_system_v5_release")

    if simulation_result is None:
        simulation_result = run_production_cutover_simulation(
            root_path,
            fixture_parent=None,
            cleanup_fixture=True,
            run_release_smoke=False,
            run_safety_regression=False,
            confirmation_phrase=confirmation_phrase,
        )

    sim_payload = simulation_result.to_dict()
    preflight_payload = sim_payload.get("preflight", {}) if isinstance(sim_payload, dict) else {}
    preflight_hash = _sha256_payload(preflight_payload if isinstance(preflight_payload, dict) else {"preflight": preflight_payload})
    release_sha = _sha256_file(release_zip_path) if release_zip_path.exists() else ""
    release_size = release_zip_path.stat().st_size if release_zip_path.exists() else 0

    ack_ok = str(acknowledgement_statement) == DEFAULT_LOCKBOX_ACKNOWLEDGEMENT_STATEMENT
    phrase_ok = str(confirmation_phrase) == DEFAULT_CUTOVER_CONFIRMATION_PHRASE
    simulation_ready = bool(getattr(simulation_result, "simulation_ready", False))
    preflight_allowed = bool(getattr(simulation_result, "preflight_cutover_allowed", False))
    operator_ok = bool(str(operator_id).strip())
    release_ok = bool(release_sha) and getattr(build_result, "status", "") == "STEP191_RELEASE_PACKAGE_BUILD_OK"

    blocking_reasons: list[str] = []
    if not operator_ok:
        blocking_reasons.append("OPERATOR_ID_REQUIRED")
    if not ack_ok:
        blocking_reasons.append("ACKNOWLEDGEMENT_STATEMENT_MISMATCH")
    if not phrase_ok:
        blocking_reasons.append("CONFIRMATION_PHRASE_MISMATCH")
    if not simulation_ready or not preflight_allowed:
        blocking_reasons.append("PREFLIGHT_NOT_READY")
    if not release_ok:
        blocking_reasons.append("RELEASE_PACKAGE_HASH_MISSING_OR_BUILD_FAILED")

    status = "STEP197_PRODUCTION_CUTOVER_LOCKBOX_CREATED" if not blocking_reasons else "STEP197_PRODUCTION_CUTOVER_LOCKBOX_BLOCKED"
    approved_at = datetime.now(timezone.utc).isoformat()

    base_payload = {
        "root": root_path.as_posix(),
        "operator_id": operator_id,
        "operator_role": operator_role,
        "approved_at_utc": approved_at,
        "approval_scope": approval_scope,
        "acknowledgement_statement": acknowledgement_statement,
        "release_package_sha256": release_sha,
        "preflight_result_sha256": preflight_hash,
        "simulation_status": getattr(simulation_result, "status", "UNKNOWN"),
    }
    approval_id = _derive_approval_id(base_payload)

    artifact = ProductionCutoverLockboxArtifact(
        status=status,
        approval_id=approval_id,
        approval_scope=approval_scope,
        root=root_path.as_posix(),
        operator_id=operator_id,
        operator_role=operator_role,
        approved_at_utc=approved_at,
        acknowledgement_statement=acknowledgement_statement,
        acknowledgement_statement_matched=ack_ok,
        confirmation_phrase_matched=phrase_ok,
        confirmation_phrase_sha256=_sha256_text(str(confirmation_phrase)),
        release_package_path=release_zip_path.as_posix(),
        release_package_sha256=release_sha,
        release_package_size_bytes=release_size,
        release_package_manifest=_release_manifest_from_build(build_result),
        preflight_status=getattr(simulation_result, "preflight_status", "UNKNOWN"),
        preflight_cutover_allowed=preflight_allowed,
        preflight_result_sha256=preflight_hash,
        simulation_status=getattr(simulation_result, "status", "UNKNOWN"),
        simulation_ready=simulation_ready,
        blocking_reasons=blocking_reasons,
    )
    artifact.artifact_sha256 = _sha256_payload(_artifact_hash_payload(artifact))

    if write_output:
        write_production_cutover_lockbox_artifact(artifact, root_path / "storage/latest/production_cutover_lockbox_latest.json")
        report_path = root_path / "data/reports" / f"production_cutover_lockbox_{artifact.approval_id}.json"
        write_production_cutover_lockbox_artifact(artifact, report_path)
        append_production_cutover_lockbox_audit(artifact, root_path / "data/events/production_cutover_lockbox_audit.jsonl")
    return artifact


def write_production_cutover_lockbox_artifact(artifact: ProductionCutoverLockboxArtifact, path: str | Path) -> Path:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(artifact.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
    return output


def append_production_cutover_lockbox_audit(artifact: ProductionCutoverLockboxArtifact, path: str | Path) -> Path:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    event = {
        "event_type": "production_cutover_lockbox",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "approval_id": artifact.approval_id,
        "status": artifact.status,
        "operator_id": artifact.operator_id,
        "approval_scope": artifact.approval_scope,
        "release_package_sha256": artifact.release_package_sha256,
        "preflight_result_sha256": artifact.preflight_result_sha256,
        "actual_cutover_executed": artifact.actual_cutover_executed,
        "actual_live_mode_enabled": artifact.actual_live_mode_enabled,
        "live_order_executed": artifact.live_order_executed,
        "telegram_real_send": artifact.telegram_real_send,
    }
    with output.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(event, sort_keys=True, ensure_ascii=False) + "\n")
    return output


def validate_production_cutover_lockbox_artifact(path: str | Path) -> ProductionCutoverLockboxValidationResult:
    artifact_path = Path(path).resolve()
    failures: list[str] = []
    try:
        data = json.loads(artifact_path.read_text(encoding="utf-8"))
    except Exception as exc:  # pragma: no cover - defensive parser guard
        return ProductionCutoverLockboxValidationResult(
            status="STEP197_PRODUCTION_CUTOVER_LOCKBOX_VALIDATION_FAILED",
            artifact_path=artifact_path.as_posix(),
            artifact_hash_valid=False,
            release_package_hash_present=False,
            preflight_hash_present=False,
            approval_identity_present=False,
            confirmation_phrase_not_stored_raw=False,
            cutover_not_executed=False,
            live_mode_not_enabled=False,
            blocking_failure_count=1,
            blocking_failures=[f"ARTIFACT_READ_FAILED:{exc}"],
        )

    stored_hash = str(data.get("artifact_sha256", ""))
    payload = dict(data)
    payload.pop("artifact_sha256", None)
    computed_hash = _sha256_payload(payload)
    artifact_hash_valid = bool(stored_hash) and stored_hash == computed_hash
    if not artifact_hash_valid:
        failures.append("ARTIFACT_HASH_MISMATCH")

    release_hash_present = bool(data.get("release_package_sha256")) and len(str(data.get("release_package_sha256"))) == 64
    if not release_hash_present:
        failures.append("RELEASE_PACKAGE_HASH_MISSING")

    preflight_hash_present = bool(data.get("preflight_result_sha256")) and len(str(data.get("preflight_result_sha256"))) == 64
    if not preflight_hash_present:
        failures.append("PREFLIGHT_HASH_MISSING")

    approval_identity_present = bool(str(data.get("operator_id", "")).strip()) and bool(data.get("approved_at_utc"))
    if not approval_identity_present:
        failures.append("APPROVAL_IDENTITY_MISSING")

    raw = json.dumps(data, ensure_ascii=False)
    confirmation_phrase_not_stored_raw = DEFAULT_CUTOVER_CONFIRMATION_PHRASE not in raw
    if not confirmation_phrase_not_stored_raw:
        failures.append("RAW_CONFIRMATION_PHRASE_STORED")

    cutover_not_executed = data.get("actual_cutover_executed") is False
    live_mode_not_enabled = data.get("actual_live_mode_enabled") is False
    if not cutover_not_executed:
        failures.append("CUTOVER_EXECUTED_IN_LOCKBOX_STEP")
    if not live_mode_not_enabled:
        failures.append("LIVE_MODE_ENABLED_IN_LOCKBOX_STEP")

    live_order = bool(data.get("live_order_executed", False))
    adapter = bool(data.get("real_adapter_call_performed", False))
    telegram = bool(data.get("telegram_real_send", False))
    auto_live = bool(data.get("auto_live_apply", False))
    if live_order:
        failures.append("LIVE_ORDER_EXECUTED")
    if adapter:
        failures.append("REAL_ADAPTER_CALL_PERFORMED")
    if telegram:
        failures.append("TELEGRAM_REAL_SEND")
    if auto_live:
        failures.append("AUTO_LIVE_APPLY")

    status = "STEP197_PRODUCTION_CUTOVER_LOCKBOX_VALIDATION_OK" if not failures else "STEP197_PRODUCTION_CUTOVER_LOCKBOX_VALIDATION_FAILED"
    return ProductionCutoverLockboxValidationResult(
        status=status,
        artifact_path=artifact_path.as_posix(),
        artifact_hash_valid=artifact_hash_valid,
        release_package_hash_present=release_hash_present,
        preflight_hash_present=preflight_hash_present,
        approval_identity_present=approval_identity_present,
        confirmation_phrase_not_stored_raw=confirmation_phrase_not_stored_raw,
        cutover_not_executed=cutover_not_executed,
        live_mode_not_enabled=live_mode_not_enabled,
        live_order_executed=live_order,
        real_adapter_call_performed=adapter,
        telegram_real_send=telegram,
        auto_live_apply=auto_live,
        blocking_failure_count=len(failures),
        blocking_failures=failures,
    )


def render_production_cutover_lockbox_report(artifact: ProductionCutoverLockboxArtifact, validation: ProductionCutoverLockboxValidationResult) -> str:
    data = artifact.to_dict()
    val = validation.to_dict()
    lines = [
        "# Step197 v5 Production Cutover Lockbox + Manual Approval Artifact",
        "",
        "## Purpose",
        "Create a tamper-evident manual approval artifact that binds operator identity, acknowledgement text, confirmation phrase hash, release package hash, and preflight result hash without applying production cutover.",
        "",
        "## Lockbox artifact",
        f"- Status: `{data['status']}`",
        f"- Approval ID: `{data['approval_id']}`",
        f"- Approval scope: `{data['approval_scope']}`",
        f"- Operator ID: `{data['operator_id']}`",
        f"- Operator role: `{data['operator_role']}`",
        f"- Approved at UTC: `{data['approved_at_utc']}`",
        f"- Acknowledgement statement matched: {data['acknowledgement_statement_matched']}",
        f"- Confirmation phrase matched: {data['confirmation_phrase_matched']}",
        f"- Release package SHA256: `{data['release_package_sha256']}`",
        f"- Preflight result SHA256: `{data['preflight_result_sha256']}`",
        f"- Preflight status: `{data['preflight_status']}`",
        f"- Preflight cutover allowed: {data['preflight_cutover_allowed']}",
        f"- Simulation ready: {data['simulation_ready']}",
        "",
        "## Validation",
        f"- Status: `{val['status']}`",
        f"- Artifact hash valid: {val['artifact_hash_valid']}",
        f"- Release package hash present: {val['release_package_hash_present']}",
        f"- Preflight hash present: {val['preflight_hash_present']}",
        f"- Approval identity present: {val['approval_identity_present']}",
        f"- Confirmation phrase not stored raw: {val['confirmation_phrase_not_stored_raw']}",
        f"- Blocking failures: {val['blocking_failure_count']}",
        "",
        "## Safety Boundary",
        f"- actual_cutover_executed: {data['actual_cutover_executed']}",
        f"- actual_live_mode_enabled: {data['actual_live_mode_enabled']}",
        f"- live_order_executed: {data['live_order_executed']}",
        f"- real_adapter_call_performed: {data['real_adapter_call_performed']}",
        f"- telegram_real_send: {data['telegram_real_send']}",
        f"- auto_live_apply: {data['auto_live_apply']}",
        f"- auto_recovery_execute: {data['auto_recovery_execute']}",
        "",
        "## Operator note",
        "This lockbox records manual approval evidence only. It does not switch live flags, call a venue adapter, send Telegram messages, or execute orders.",
    ]
    return "\n".join(lines) + "\n"
