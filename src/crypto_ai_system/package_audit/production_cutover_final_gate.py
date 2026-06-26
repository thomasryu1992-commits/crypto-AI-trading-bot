from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from .production_cutover_lockbox import (
    DEFAULT_CUTOVER_CONFIRMATION_PHRASE,
    validate_production_cutover_lockbox_artifact,
)

FINAL_GATE_READY_SCOPE = "final_gate_ready_only"
REQUIRED_LOCKBOX_STATUS = "STEP197_PRODUCTION_CUTOVER_LOCKBOX_CREATED"
REQUIRED_LOCKBOX_VALIDATION_STATUS = "STEP197_PRODUCTION_CUTOVER_LOCKBOX_VALIDATION_OK"


@dataclass
class ProductionCutoverFinalGateResult:
    status: str
    gate_id: str
    root: str
    lockbox_path: str
    lockbox_status: str
    lockbox_validation_status: str
    lockbox_approval_id: str
    lockbox_operator_id: str
    lockbox_operator_role: str
    lockbox_artifact_sha256: str
    lockbox_release_package_sha256: str
    lockbox_preflight_result_sha256: str
    lockbox_preflight_status: str
    lockbox_preflight_cutover_allowed: bool
    lockbox_simulation_ready: bool
    lockbox_confirmation_phrase_matched: bool
    lockbox_acknowledgement_statement_matched: bool
    final_gate_ready: bool
    ready_scope: str = FINAL_GATE_READY_SCOPE
    final_gate_only: bool = True
    cutover_execution_allowed: bool = False
    live_mode_enable_allowed: bool = False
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
    warning_reasons: List[str] = field(default_factory=list)
    timestamp_utc: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    result_sha256: str = ""

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


@dataclass
class ProductionCutoverFinalGateValidationResult:
    status: str
    result_path: str
    result_hash_valid: bool
    final_gate_ready: bool
    lockbox_validation_ok: bool
    lockbox_hash_present: bool
    release_package_hash_present: bool
    preflight_hash_present: bool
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


def _sha256_payload(payload: Dict[str, object]) -> str:
    return _sha256_text(_canonical_json(payload))


def _result_hash_payload(result: ProductionCutoverFinalGateResult) -> Dict[str, object]:
    payload = result.to_dict()
    payload.pop("result_sha256", None)
    return payload


def _read_json(path: Path) -> Dict[str, object]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _derive_gate_id(payload: Dict[str, object]) -> str:
    return _sha256_payload(payload)[:24]


def evaluate_production_cutover_final_gate(
    root: str | Path,
    *,
    lockbox_path: str | Path | None = None,
    required_operator_role: str = "admin",
    write_output: bool = True,
) -> ProductionCutoverFinalGateResult:
    """Evaluate the final production cutover gate without enabling live mode.

    Step198 consumes the Step197 lockbox artifact and marks the system as
    `final_gate_ready` only when the lockbox is valid, the preflight chain was
    production-ready, and the operator evidence is present. This function never
    flips live flags, never calls venue adapters, and never sends Telegram.
    """
    root_path = Path(root).resolve()
    lockbox_file = Path(lockbox_path).resolve() if lockbox_path else root_path / "storage/latest/production_cutover_lockbox_latest.json"
    lockbox_data = _read_json(lockbox_file)
    validation = validate_production_cutover_lockbox_artifact(lockbox_file) if lockbox_file.exists() else None

    blocking: list[str] = []
    warnings: list[str] = []

    if not lockbox_file.exists():
        blocking.append("LOCKBOX_ARTIFACT_MISSING")
    if not lockbox_data:
        blocking.append("LOCKBOX_ARTIFACT_UNREADABLE")

    lockbox_validation_status = validation.status if validation else "LOCKBOX_VALIDATION_SKIPPED"
    if lockbox_validation_status != REQUIRED_LOCKBOX_VALIDATION_STATUS:
        blocking.append("LOCKBOX_VALIDATION_NOT_OK")

    lockbox_status = str(lockbox_data.get("status", "UNKNOWN"))
    if lockbox_status != REQUIRED_LOCKBOX_STATUS:
        blocking.append("LOCKBOX_STATUS_NOT_CREATED")

    operator_role = str(lockbox_data.get("operator_role", ""))
    if required_operator_role and operator_role != required_operator_role:
        blocking.append("LOCKBOX_OPERATOR_ROLE_NOT_ADMIN")

    if not bool(lockbox_data.get("preflight_cutover_allowed", False)):
        blocking.append("LOCKBOX_PREFLIGHT_CUTOVER_NOT_ALLOWED")
    if not bool(lockbox_data.get("simulation_ready", False)):
        blocking.append("LOCKBOX_SIMULATION_NOT_READY")
    if not bool(lockbox_data.get("confirmation_phrase_matched", False)):
        blocking.append("LOCKBOX_CONFIRMATION_PHRASE_NOT_MATCHED")
    if not bool(lockbox_data.get("acknowledgement_statement_matched", False)):
        blocking.append("LOCKBOX_ACKNOWLEDGEMENT_NOT_MATCHED")

    if bool(lockbox_data.get("actual_cutover_executed", False)):
        blocking.append("LOCKBOX_ALREADY_EXECUTED_CUTOVER")
    if bool(lockbox_data.get("actual_live_mode_enabled", False)):
        blocking.append("LOCKBOX_ALREADY_ENABLED_LIVE_MODE")
    if bool(lockbox_data.get("live_order_executed", False)):
        blocking.append("LOCKBOX_LIVE_ORDER_EXECUTED")
    if bool(lockbox_data.get("real_adapter_call_performed", False)):
        blocking.append("LOCKBOX_REAL_ADAPTER_CALL_PERFORMED")
    if bool(lockbox_data.get("telegram_real_send", False)):
        blocking.append("LOCKBOX_TELEGRAM_REAL_SEND")

    release_hash = str(lockbox_data.get("release_package_sha256", ""))
    preflight_hash = str(lockbox_data.get("preflight_result_sha256", ""))
    artifact_hash = str(lockbox_data.get("artifact_sha256", ""))
    if len(release_hash) != 64:
        blocking.append("LOCKBOX_RELEASE_HASH_MISSING")
    if len(preflight_hash) != 64:
        blocking.append("LOCKBOX_PREFLIGHT_HASH_MISSING")
    if len(artifact_hash) != 64:
        blocking.append("LOCKBOX_ARTIFACT_HASH_MISSING")

    operator_id = str(lockbox_data.get("operator_id", ""))
    if not operator_id.strip():
        blocking.append("LOCKBOX_OPERATOR_ID_MISSING")

    raw_payload = json.dumps(lockbox_data, ensure_ascii=False)
    if DEFAULT_CUTOVER_CONFIRMATION_PHRASE in raw_payload:
        blocking.append("RAW_CONFIRMATION_PHRASE_STORED_IN_LOCKBOX")

    if str(lockbox_data.get("approval_scope", "")) != "simulation_ready_only":
        warnings.append("LOCKBOX_APPROVAL_SCOPE_NOT_SIMULATION_READY_ONLY")

    final_ready = not blocking
    status = "STEP198_PRODUCTION_CUTOVER_FINAL_GATE_READY" if final_ready else "STEP198_PRODUCTION_CUTOVER_FINAL_GATE_BLOCKED"

    base_payload = {
        "root": root_path.as_posix(),
        "lockbox_path": lockbox_file.as_posix(),
        "lockbox_approval_id": str(lockbox_data.get("approval_id", "")),
        "lockbox_artifact_sha256": artifact_hash,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "ready_scope": FINAL_GATE_READY_SCOPE,
    }
    gate_id = _derive_gate_id(base_payload)

    result = ProductionCutoverFinalGateResult(
        status=status,
        gate_id=gate_id,
        root=root_path.as_posix(),
        lockbox_path=lockbox_file.as_posix(),
        lockbox_status=lockbox_status,
        lockbox_validation_status=lockbox_validation_status,
        lockbox_approval_id=str(lockbox_data.get("approval_id", "")),
        lockbox_operator_id=operator_id,
        lockbox_operator_role=operator_role,
        lockbox_artifact_sha256=artifact_hash,
        lockbox_release_package_sha256=release_hash,
        lockbox_preflight_result_sha256=preflight_hash,
        lockbox_preflight_status=str(lockbox_data.get("preflight_status", "")),
        lockbox_preflight_cutover_allowed=bool(lockbox_data.get("preflight_cutover_allowed", False)),
        lockbox_simulation_ready=bool(lockbox_data.get("simulation_ready", False)),
        lockbox_confirmation_phrase_matched=bool(lockbox_data.get("confirmation_phrase_matched", False)),
        lockbox_acknowledgement_statement_matched=bool(lockbox_data.get("acknowledgement_statement_matched", False)),
        final_gate_ready=final_ready,
        blocking_reasons=blocking,
        warning_reasons=warnings,
    )
    result.result_sha256 = _sha256_payload(_result_hash_payload(result))

    if write_output:
        write_production_cutover_final_gate_result(result, root_path / "storage/latest/production_cutover_final_gate_latest.json")
        write_production_cutover_final_gate_result(result, root_path / "data/reports/step198_production_cutover_final_gate_result.json")
        append_production_cutover_final_gate_audit(result, root_path / "data/events/production_cutover_final_gate_audit.jsonl")
    return result


def write_production_cutover_final_gate_result(result: ProductionCutoverFinalGateResult, path: str | Path) -> Path:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
    return output


def append_production_cutover_final_gate_audit(result: ProductionCutoverFinalGateResult, path: str | Path) -> Path:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    event = {
        "event_type": "production_cutover_final_gate",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "gate_id": result.gate_id,
        "status": result.status,
        "final_gate_ready": result.final_gate_ready,
        "lockbox_approval_id": result.lockbox_approval_id,
        "lockbox_operator_id": result.lockbox_operator_id,
        "lockbox_artifact_sha256": result.lockbox_artifact_sha256,
        "release_package_sha256": result.lockbox_release_package_sha256,
        "preflight_result_sha256": result.lockbox_preflight_result_sha256,
        "actual_cutover_executed": result.actual_cutover_executed,
        "actual_live_mode_enabled": result.actual_live_mode_enabled,
        "live_order_executed": result.live_order_executed,
        "telegram_real_send": result.telegram_real_send,
    }
    with output.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(event, sort_keys=True, ensure_ascii=False) + "\n")
    return output


def validate_production_cutover_final_gate_result(path: str | Path) -> ProductionCutoverFinalGateValidationResult:
    result_path = Path(path).resolve()
    failures: list[str] = []
    data = _read_json(result_path)
    if not data:
        return ProductionCutoverFinalGateValidationResult(
            status="STEP198_PRODUCTION_CUTOVER_FINAL_GATE_VALIDATION_FAILED",
            result_path=result_path.as_posix(),
            result_hash_valid=False,
            final_gate_ready=False,
            lockbox_validation_ok=False,
            lockbox_hash_present=False,
            release_package_hash_present=False,
            preflight_hash_present=False,
            confirmation_phrase_not_stored_raw=False,
            cutover_not_executed=False,
            live_mode_not_enabled=False,
            blocking_failure_count=1,
            blocking_failures=["FINAL_GATE_RESULT_UNREADABLE"],
        )

    stored_hash = str(data.get("result_sha256", ""))
    payload = dict(data)
    payload.pop("result_sha256", None)
    computed_hash = _sha256_payload(payload)
    result_hash_valid = bool(stored_hash) and stored_hash == computed_hash
    if not result_hash_valid:
        failures.append("FINAL_GATE_RESULT_HASH_MISMATCH")

    final_ready = data.get("status") == "STEP198_PRODUCTION_CUTOVER_FINAL_GATE_READY" and data.get("final_gate_ready") is True
    if not final_ready:
        failures.append("FINAL_GATE_NOT_READY")

    lockbox_validation_ok = data.get("lockbox_validation_status") == REQUIRED_LOCKBOX_VALIDATION_STATUS
    if not lockbox_validation_ok:
        failures.append("LOCKBOX_VALIDATION_NOT_OK")

    lockbox_hash_present = len(str(data.get("lockbox_artifact_sha256", ""))) == 64
    release_hash_present = len(str(data.get("lockbox_release_package_sha256", ""))) == 64
    preflight_hash_present = len(str(data.get("lockbox_preflight_result_sha256", ""))) == 64
    if not lockbox_hash_present:
        failures.append("LOCKBOX_HASH_MISSING")
    if not release_hash_present:
        failures.append("RELEASE_PACKAGE_HASH_MISSING")
    if not preflight_hash_present:
        failures.append("PREFLIGHT_HASH_MISSING")

    raw = json.dumps(data, ensure_ascii=False)
    confirmation_phrase_not_stored_raw = DEFAULT_CUTOVER_CONFIRMATION_PHRASE not in raw
    if not confirmation_phrase_not_stored_raw:
        failures.append("RAW_CONFIRMATION_PHRASE_STORED")

    cutover_not_executed = data.get("actual_cutover_executed") is False and data.get("cutover_execution_allowed") is False
    live_mode_not_enabled = data.get("actual_live_mode_enabled") is False and data.get("live_mode_enable_allowed") is False
    if not cutover_not_executed:
        failures.append("CUTOVER_EXECUTION_ALLOWED_OR_EXECUTED")
    if not live_mode_not_enabled:
        failures.append("LIVE_MODE_ENABLE_ALLOWED_OR_ENABLED")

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

    status = "STEP198_PRODUCTION_CUTOVER_FINAL_GATE_VALIDATION_OK" if not failures else "STEP198_PRODUCTION_CUTOVER_FINAL_GATE_VALIDATION_FAILED"
    return ProductionCutoverFinalGateValidationResult(
        status=status,
        result_path=result_path.as_posix(),
        result_hash_valid=result_hash_valid,
        final_gate_ready=final_ready,
        lockbox_validation_ok=lockbox_validation_ok,
        lockbox_hash_present=lockbox_hash_present,
        release_package_hash_present=release_hash_present,
        preflight_hash_present=preflight_hash_present,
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


def render_production_cutover_final_gate_report(
    result: ProductionCutoverFinalGateResult,
    validation: ProductionCutoverFinalGateValidationResult,
) -> str:
    data = result.to_dict()
    val = validation.to_dict()
    lines = [
        "# Step198 v5 Production Cutover Final Gate — Still No Live Execution",
        "",
        "## Purpose",
        "Validate that a Step197 lockbox artifact is sufficient to mark the final production cutover gate as ready, while still refusing to execute cutover or enable live mode.",
        "",
        "## Final gate result",
        f"- Status: `{data['status']}`",
        f"- Gate ID: `{data['gate_id']}`",
        f"- Ready scope: `{data['ready_scope']}`",
        f"- Final gate ready: {data['final_gate_ready']}",
        f"- Cutover execution allowed: {data['cutover_execution_allowed']}",
        f"- Live mode enable allowed: {data['live_mode_enable_allowed']}",
        f"- Lockbox approval ID: `{data['lockbox_approval_id']}`",
        f"- Lockbox operator ID: `{data['lockbox_operator_id']}`",
        f"- Lockbox operator role: `{data['lockbox_operator_role']}`",
        f"- Lockbox validation status: `{data['lockbox_validation_status']}`",
        f"- Lockbox preflight status: `{data['lockbox_preflight_status']}`",
        f"- Lockbox preflight cutover allowed: {data['lockbox_preflight_cutover_allowed']}",
        f"- Lockbox simulation ready: {data['lockbox_simulation_ready']}",
        f"- Blocking reasons: {len(data['blocking_reasons'])}",
        "",
        "## Validation",
        f"- Status: `{val['status']}`",
        f"- Result hash valid: {val['result_hash_valid']}",
        f"- Final gate ready: {val['final_gate_ready']}",
        f"- Lockbox validation OK: {val['lockbox_validation_ok']}",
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
        "This final gate is a ready-state artifact only. It does not switch live flags, call any venue adapter, submit orders, or send Telegram messages.",
    ]
    return "\n".join(lines) + "\n"
