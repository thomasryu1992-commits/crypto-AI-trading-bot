from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from .production_cutover_final_gate import validate_production_cutover_final_gate_result
from .production_cutover_lockbox import DEFAULT_CUTOVER_CONFIRMATION_PHRASE, validate_production_cutover_lockbox_artifact
from .runtime_config_validator import validate_runtime_config
from .secrets_policy import validate_secrets_policy

CHECKLIST_SCOPE = "operator_review_only"


@dataclass
class OperatorChecklistItem:
    item_id: str
    title: str
    status: str
    required: bool = True
    evidence: str = ""
    operator_action: str = ""
    blocking_if_failed: bool = True

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


@dataclass
class ProductionCutoverOperatorChecklistResult:
    status: str
    checklist_id: str
    root: str
    json_path: str
    markdown_path: str
    checklist_scope: str
    final_gate_path: str
    lockbox_path: str
    release_package_path: str
    lockbox_approval_id: str
    lockbox_operator_id: str
    lockbox_operator_role: str
    release_package_sha256: str
    lockbox_artifact_sha256: str
    final_gate_result_sha256: str
    preflight_result_sha256: str
    final_gate_ready: bool
    final_gate_status: str
    lockbox_validation_status: str
    final_gate_validation_status: str
    runtime_config_status: str
    secrets_policy_status: str
    env_template_safe: bool
    settings_yaml_safe: bool
    operator_allowlist_safe: bool
    release_profile_safe: bool
    gitignore_safe: bool
    local_override_policy_safe: bool
    release_zip_secret_safe: bool
    checklist_item_count: int
    passed_item_count: int
    failed_item_count: int
    blocking_failure_count: int
    blocking_failures: List[str] = field(default_factory=list)
    checklist_ready_for_operator_review: bool = False
    production_cutover_executable: bool = False
    live_mode_enable_allowed: bool = False
    actual_cutover_executed: bool = False
    actual_live_mode_enabled: bool = False
    live_order_executed: bool = False
    real_adapter_call_performed: bool = False
    telegram_real_send: bool = False
    auto_live_apply: bool = False
    auto_recovery_execute: bool = False
    destructive_action_performed: bool = False
    functional_code_removed: bool = False
    items: List[Dict[str, object]] = field(default_factory=list)
    timestamp_utc: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    result_sha256: str = ""

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


@dataclass
class ProductionCutoverOperatorChecklistValidationResult:
    status: str
    result_path: str
    markdown_path: str
    result_hash_valid: bool
    markdown_exists: bool
    checklist_ready_for_operator_review: bool
    production_cutover_not_executable: bool
    live_mode_not_allowed: bool
    raw_confirmation_phrase_absent: bool
    hashes_present: bool
    env_and_secrets_safe: bool
    final_gate_ready: bool
    blocking_failure_count: int
    blocking_failures: List[str] = field(default_factory=list)
    live_order_executed: bool = False
    real_adapter_call_performed: bool = False
    telegram_real_send: bool = False
    auto_live_apply: bool = False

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


def _result_hash_payload(result: ProductionCutoverOperatorChecklistResult) -> Dict[str, object]:
    payload = result.to_dict()
    payload.pop("result_sha256", None)
    return payload


def _derive_checklist_id(payload: Dict[str, object]) -> str:
    return _sha256_payload(payload)[:24]


def _item(item_id: str, title: str, ok: bool, evidence: str, action: str, *, required: bool = True, blocking: bool = True) -> OperatorChecklistItem:
    return OperatorChecklistItem(
        item_id=item_id,
        title=title,
        status="PASS" if ok else "FAIL",
        required=required,
        evidence=evidence,
        operator_action=action,
        blocking_if_failed=blocking,
    )


def export_production_cutover_operator_checklist(
    root: str | Path,
    *,
    final_gate_path: str | Path | None = None,
    lockbox_path: str | Path | None = None,
    release_zip: str | Path | None = None,
    write_output: bool = True,
) -> ProductionCutoverOperatorChecklistResult:
    """Export human-review artifacts for production cutover evidence.

    Step199 is intentionally review-only: it aggregates Step193/194/197/198
    evidence into Markdown and JSON checklists for a human operator. It never
    enables live mode, never flips production flags, never calls adapters, and
    never sends Telegram messages.
    """
    root_path = Path(root).resolve()
    final_gate_file = Path(final_gate_path).resolve() if final_gate_path else root_path / "storage/latest/production_cutover_final_gate_latest.json"
    lockbox_file = Path(lockbox_path).resolve() if lockbox_path else root_path / "storage/latest/production_cutover_lockbox_latest.json"
    final_gate = _read_json(final_gate_file)
    lockbox = _read_json(lockbox_file)

    release_zip_path = Path(release_zip).resolve() if release_zip else Path(str(lockbox.get("release_package_path") or root_path / "dist/step197_lockbox_release_package.zip")).resolve()

    final_validation = validate_production_cutover_final_gate_result(final_gate_file) if final_gate_file.exists() else None
    lockbox_validation = validate_production_cutover_lockbox_artifact(lockbox_file) if lockbox_file.exists() else None
    runtime_config = validate_runtime_config(root_path, release_zip=release_zip_path if release_zip_path.exists() else None)
    secrets_policy = validate_secrets_policy(root_path, release_zip=release_zip_path if release_zip_path.exists() else None)

    final_gate_status = str(final_gate.get("status", "MISSING"))
    final_gate_ready = final_gate_status == "STEP198_PRODUCTION_CUTOVER_FINAL_GATE_READY" and final_gate.get("final_gate_ready") is True
    final_gate_hash = str(final_gate.get("result_sha256", ""))
    lockbox_hash = str(lockbox.get("artifact_sha256", ""))
    release_hash = str(lockbox.get("release_package_sha256", "")) or _sha256_file(release_zip_path)
    preflight_hash = str(lockbox.get("preflight_result_sha256", ""))

    final_validation_ok = final_validation is not None and final_validation.status == "STEP198_PRODUCTION_CUTOVER_FINAL_GATE_VALIDATION_OK"
    lockbox_validation_ok = lockbox_validation is not None and lockbox_validation.status == "STEP197_PRODUCTION_CUTOVER_LOCKBOX_VALIDATION_OK"
    runtime_ok = runtime_config.status == "STEP193_RUNTIME_CONFIG_VALIDATION_OK"
    secrets_ok = secrets_policy.status == "STEP194_SECRETS_POLICY_VALIDATION_OK"
    hashes_present = all(len(v) == 64 for v in [release_hash, lockbox_hash, final_gate_hash, preflight_hash])

    items = [
        _item(
            "release_hash_verified",
            "Release package hash is present and bound to the approval evidence.",
            len(release_hash) == 64,
            f"release_package_sha256={release_hash or 'MISSING'}",
            "Confirm this hash matches the release ZIP you intend to deploy.",
        ),
        _item(
            "lockbox_hash_verified",
            "Step197 lockbox artifact hash is present and validation passed.",
            len(lockbox_hash) == 64 and lockbox_validation_ok,
            f"lockbox_artifact_sha256={lockbox_hash or 'MISSING'}; validation={lockbox_validation.status if lockbox_validation else 'MISSING'}",
            "Review the lockbox artifact and approval identity before any real cutover procedure.",
        ),
        _item(
            "final_gate_hash_verified",
            "Step198 final gate result hash is present and validation passed.",
            len(final_gate_hash) == 64 and final_validation_ok,
            f"final_gate_result_sha256={final_gate_hash or 'MISSING'}; validation={final_validation.status if final_validation else 'MISSING'}",
            "Confirm final gate status is ready but still non-executable.",
        ),
        _item(
            "preflight_hash_verified",
            "Production preflight result hash is present in the lockbox evidence.",
            len(preflight_hash) == 64,
            f"preflight_result_sha256={preflight_hash or 'MISSING'}",
            "Confirm the referenced preflight run belongs to the package you are reviewing.",
        ),
        _item(
            "runtime_config_safe",
            "Runtime config and env template remain safe by default.",
            runtime_ok and runtime_config.env_template_safe and runtime_config.settings_yaml_safe,
            f"runtime_config_status={runtime_config.status}; env_template_safe={runtime_config.env_template_safe}; settings_yaml_safe={runtime_config.settings_yaml_safe}",
            "Review .env.example and config/settings.yaml for live-disabled defaults.",
        ),
        _item(
            "operator_allowlist_template_safe",
            "Operator allowlist template is safe and real allowlist remains local-only.",
            runtime_config.operator_allowlist_safe,
            f"operator_allowlist_safe={runtime_config.operator_allowlist_safe}",
            "Create/verify local config/operator_allowlist.json outside release ZIP before real operations.",
        ),
        _item(
            "secrets_policy_safe",
            "Secrets and local override files are excluded from release artifacts.",
            secrets_ok and secrets_policy.release_zip_safe and secrets_policy.leaked_secret_count == 0,
            f"secrets_policy_status={secrets_policy.status}; release_zip_safe={secrets_policy.release_zip_safe}; leaked_secret_count={secrets_policy.leaked_secret_count}",
            "Confirm real .env, venue credentials, and Telegram token are local-only and not committed.",
        ),
        _item(
            "final_gate_ready_only",
            "Final gate is ready for operator review but does not allow execution.",
            final_gate_ready and final_gate.get("cutover_execution_allowed") is False and final_gate.get("live_mode_enable_allowed") is False,
            f"final_gate_status={final_gate_status}; cutover_execution_allowed={final_gate.get('cutover_execution_allowed')}; live_mode_enable_allowed={final_gate.get('live_mode_enable_allowed')}",
            "Do not treat this checklist as an execution trigger; it is review evidence only.",
        ),
        _item(
            "no_live_side_effects",
            "No live order, adapter call, Telegram real send, or auto-live apply was performed.",
            not any(bool(final_gate.get(k, False)) for k in ["actual_cutover_executed", "actual_live_mode_enabled", "live_order_executed", "real_adapter_call_performed", "telegram_real_send", "auto_live_apply", "auto_recovery_execute"]),
            "actual_cutover_executed=False; actual_live_mode_enabled=False; live_order_executed=False; telegram_real_send=False",
            "Keep this property true until an explicitly separate production cutover implementation is approved.",
        ),
        _item(
            "human_operator_review_required",
            "Human operator review is still required before any separate production cutover implementation.",
            True,
            "checklist_scope=operator_review_only; production_cutover_executable=False",
            "Operator must review package hash, final gate hash, lockbox hash, env/secrets state, and local venue credentials manually.",
            blocking=False,
        ),
    ]

    blocking_failures = [it.item_id for it in items if it.required and it.blocking_if_failed and it.status != "PASS"]
    passed_count = sum(1 for it in items if it.status == "PASS")
    failed_count = len(items) - passed_count
    checklist_ready = not blocking_failures
    checklist_id_payload = {
        "root": root_path.as_posix(),
        "release_package_sha256": release_hash,
        "lockbox_artifact_sha256": lockbox_hash,
        "final_gate_result_sha256": final_gate_hash,
        "preflight_result_sha256": preflight_hash,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "scope": CHECKLIST_SCOPE,
    }
    checklist_id = _derive_checklist_id(checklist_id_payload)

    json_path = root_path / "storage/latest/production_cutover_operator_checklist_latest.json"
    markdown_path = root_path / "data/reports/production_cutover_operator_checklist.md"

    result = ProductionCutoverOperatorChecklistResult(
        status="STEP199_PRODUCTION_CUTOVER_OPERATOR_CHECKLIST_EXPORTED" if checklist_ready else "STEP199_PRODUCTION_CUTOVER_OPERATOR_CHECKLIST_BLOCKED",
        checklist_id=checklist_id,
        root=root_path.as_posix(),
        json_path=json_path.as_posix(),
        markdown_path=markdown_path.as_posix(),
        checklist_scope=CHECKLIST_SCOPE,
        final_gate_path=final_gate_file.as_posix(),
        lockbox_path=lockbox_file.as_posix(),
        release_package_path=release_zip_path.as_posix(),
        lockbox_approval_id=str(lockbox.get("approval_id", "")),
        lockbox_operator_id=str(lockbox.get("operator_id", "")),
        lockbox_operator_role=str(lockbox.get("operator_role", "")),
        release_package_sha256=release_hash,
        lockbox_artifact_sha256=lockbox_hash,
        final_gate_result_sha256=final_gate_hash,
        preflight_result_sha256=preflight_hash,
        final_gate_ready=final_gate_ready,
        final_gate_status=final_gate_status,
        lockbox_validation_status=lockbox_validation.status if lockbox_validation else "MISSING",
        final_gate_validation_status=final_validation.status if final_validation else "MISSING",
        runtime_config_status=runtime_config.status,
        secrets_policy_status=secrets_policy.status,
        env_template_safe=runtime_config.env_template_safe,
        settings_yaml_safe=runtime_config.settings_yaml_safe,
        operator_allowlist_safe=runtime_config.operator_allowlist_safe,
        release_profile_safe=runtime_config.release_profile_safe,
        gitignore_safe=secrets_policy.gitignore_safe,
        local_override_policy_safe=secrets_policy.local_override_policy_safe,
        release_zip_secret_safe=secrets_policy.release_zip_safe,
        checklist_item_count=len(items),
        passed_item_count=passed_count,
        failed_item_count=failed_count,
        blocking_failure_count=len(blocking_failures),
        blocking_failures=blocking_failures,
        checklist_ready_for_operator_review=checklist_ready,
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
        items=[it.to_dict() for it in items],
    )
    result.result_sha256 = _sha256_payload(_result_hash_payload(result))

    if write_output:
        write_production_cutover_operator_checklist(result, json_path, markdown_path)
        write_production_cutover_operator_checklist(result, root_path / "data/reports/step199_production_cutover_operator_checklist_result.json", markdown_path)
        append_production_cutover_operator_checklist_audit(result, root_path / "data/events/production_cutover_operator_checklist_audit.jsonl")
    return result


def render_production_cutover_operator_checklist_markdown(result: ProductionCutoverOperatorChecklistResult) -> str:
    data = result.to_dict()
    lines = [
        "# Step199 v5 Production Cutover Operator Checklist Export",
        "",
        "## Purpose",
        "This checklist is a human-review artifact only. It does not execute production cutover, enable live mode, call venue adapters, submit orders, or send Telegram messages.",
        "",
        "## Evidence summary",
        f"- Checklist ID: `{data['checklist_id']}`",
        f"- Checklist scope: `{data['checklist_scope']}`",
        f"- Status: `{data['status']}`",
        f"- Lockbox approval ID: `{data['lockbox_approval_id']}`",
        f"- Operator ID: `{data['lockbox_operator_id']}`",
        f"- Operator role: `{data['lockbox_operator_role']}`",
        f"- Release package SHA256: `{data['release_package_sha256']}`",
        f"- Lockbox artifact SHA256: `{data['lockbox_artifact_sha256']}`",
        f"- Final gate result SHA256: `{data['final_gate_result_sha256']}`",
        f"- Preflight result SHA256: `{data['preflight_result_sha256']}`",
        "",
        "## Config / secrets status",
        f"- Runtime config status: `{data['runtime_config_status']}`",
        f"- Secrets policy status: `{data['secrets_policy_status']}`",
        f"- Env template safe: {data['env_template_safe']}",
        f"- Settings YAML safe: {data['settings_yaml_safe']}",
        f"- Operator allowlist template safe: {data['operator_allowlist_safe']}",
        f"- Release ZIP secret safe: {data['release_zip_secret_safe']}",
        "",
        "## Required operator checklist",
    ]
    for item in data["items"]:
        checked = "x" if item.get("status") == "PASS" else " "
        lines.extend([
            f"- [{checked}] **{item.get('item_id')}** — {item.get('title')}",
            f"  - Status: `{item.get('status')}`",
            f"  - Evidence: {item.get('evidence')}",
            f"  - Operator action: {item.get('operator_action')}",
        ])
    lines.extend([
        "",
        "## Final safety boundary",
        f"- checklist_ready_for_operator_review: {data['checklist_ready_for_operator_review']}",
        f"- production_cutover_executable: {data['production_cutover_executable']}",
        f"- live_mode_enable_allowed: {data['live_mode_enable_allowed']}",
        f"- actual_cutover_executed: {data['actual_cutover_executed']}",
        f"- actual_live_mode_enabled: {data['actual_live_mode_enabled']}",
        f"- live_order_executed: {data['live_order_executed']}",
        f"- real_adapter_call_performed: {data['real_adapter_call_performed']}",
        f"- telegram_real_send: {data['telegram_real_send']}",
        f"- auto_live_apply: {data['auto_live_apply']}",
        "",
        "## Operator note",
        "A separate implementation and an explicit operator action would be required to perform an actual production cutover. This artifact must remain review-only.",
    ])
    return "\n".join(lines) + "\n"


def write_production_cutover_operator_checklist(
    result: ProductionCutoverOperatorChecklistResult,
    json_path: str | Path,
    markdown_path: str | Path,
) -> tuple[Path, Path]:
    json_output = Path(json_path)
    md_output = Path(markdown_path)
    json_output.parent.mkdir(parents=True, exist_ok=True)
    md_output.parent.mkdir(parents=True, exist_ok=True)
    json_output.write_text(json.dumps(result.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
    md_output.write_text(render_production_cutover_operator_checklist_markdown(result), encoding="utf-8")
    return json_output, md_output


def append_production_cutover_operator_checklist_audit(result: ProductionCutoverOperatorChecklistResult, path: str | Path) -> Path:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    event = {
        "event_type": "production_cutover_operator_checklist_export",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "checklist_id": result.checklist_id,
        "status": result.status,
        "lockbox_approval_id": result.lockbox_approval_id,
        "release_package_sha256": result.release_package_sha256,
        "lockbox_artifact_sha256": result.lockbox_artifact_sha256,
        "final_gate_result_sha256": result.final_gate_result_sha256,
        "checklist_ready_for_operator_review": result.checklist_ready_for_operator_review,
        "production_cutover_executable": result.production_cutover_executable,
        "actual_cutover_executed": result.actual_cutover_executed,
        "actual_live_mode_enabled": result.actual_live_mode_enabled,
        "live_order_executed": result.live_order_executed,
        "telegram_real_send": result.telegram_real_send,
    }
    with output.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(event, sort_keys=True, ensure_ascii=False) + "\n")
    return output


def validate_production_cutover_operator_checklist(path: str | Path) -> ProductionCutoverOperatorChecklistValidationResult:
    result_path = Path(path).resolve()
    data = _read_json(result_path)
    failures: list[str] = []
    if not data:
        return ProductionCutoverOperatorChecklistValidationResult(
            status="STEP199_PRODUCTION_CUTOVER_OPERATOR_CHECKLIST_VALIDATION_FAILED",
            result_path=result_path.as_posix(),
            markdown_path="",
            result_hash_valid=False,
            markdown_exists=False,
            checklist_ready_for_operator_review=False,
            production_cutover_not_executable=False,
            live_mode_not_allowed=False,
            raw_confirmation_phrase_absent=False,
            hashes_present=False,
            env_and_secrets_safe=False,
            final_gate_ready=False,
            blocking_failure_count=1,
            blocking_failures=["CHECKLIST_RESULT_UNREADABLE"],
        )

    stored_hash = str(data.get("result_sha256", ""))
    payload = dict(data)
    payload.pop("result_sha256", None)
    result_hash_valid = bool(stored_hash) and stored_hash == _sha256_payload(payload)
    if not result_hash_valid:
        failures.append("CHECKLIST_RESULT_HASH_MISMATCH")

    markdown_path = Path(str(data.get("markdown_path", "")))
    markdown_exists = markdown_path.exists() and markdown_path.is_file()
    if not markdown_exists:
        failures.append("CHECKLIST_MARKDOWN_MISSING")

    raw_combined = json.dumps(data, ensure_ascii=False)
    if markdown_exists:
        raw_combined += "\n" + markdown_path.read_text(encoding="utf-8")
    raw_phrase_absent = DEFAULT_CUTOVER_CONFIRMATION_PHRASE not in raw_combined
    if not raw_phrase_absent:
        failures.append("RAW_CONFIRMATION_PHRASE_STORED")

    hashes_present = all(len(str(data.get(key, ""))) == 64 for key in [
        "release_package_sha256",
        "lockbox_artifact_sha256",
        "final_gate_result_sha256",
        "preflight_result_sha256",
    ])
    if not hashes_present:
        failures.append("REQUIRED_HASH_MISSING")

    final_ready = data.get("final_gate_ready") is True and data.get("final_gate_status") == "STEP198_PRODUCTION_CUTOVER_FINAL_GATE_READY"
    if not final_ready:
        failures.append("FINAL_GATE_NOT_READY")

    env_and_secrets_safe = (
        data.get("runtime_config_status") == "STEP193_RUNTIME_CONFIG_VALIDATION_OK"
        and data.get("secrets_policy_status") == "STEP194_SECRETS_POLICY_VALIDATION_OK"
        and data.get("env_template_safe") is True
        and data.get("settings_yaml_safe") is True
        and data.get("release_zip_secret_safe") is True
    )
    if not env_and_secrets_safe:
        failures.append("ENV_OR_SECRETS_NOT_SAFE")

    checklist_ready = data.get("checklist_ready_for_operator_review") is True and int(data.get("blocking_failure_count", 1)) == 0
    if not checklist_ready:
        failures.append("CHECKLIST_NOT_READY_FOR_OPERATOR_REVIEW")

    cutover_not_executable = data.get("production_cutover_executable") is False and data.get("actual_cutover_executed") is False
    live_mode_not_allowed = data.get("live_mode_enable_allowed") is False and data.get("actual_live_mode_enabled") is False
    if not cutover_not_executable:
        failures.append("CUTOVER_EXECUTABLE_OR_EXECUTED")
    if not live_mode_not_allowed:
        failures.append("LIVE_MODE_ALLOWED_OR_ENABLED")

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

    status = "STEP199_PRODUCTION_CUTOVER_OPERATOR_CHECKLIST_VALIDATION_OK" if not failures else "STEP199_PRODUCTION_CUTOVER_OPERATOR_CHECKLIST_VALIDATION_FAILED"
    return ProductionCutoverOperatorChecklistValidationResult(
        status=status,
        result_path=result_path.as_posix(),
        markdown_path=str(markdown_path),
        result_hash_valid=result_hash_valid,
        markdown_exists=markdown_exists,
        checklist_ready_for_operator_review=checklist_ready,
        production_cutover_not_executable=cutover_not_executable,
        live_mode_not_allowed=live_mode_not_allowed,
        raw_confirmation_phrase_absent=raw_phrase_absent,
        hashes_present=hashes_present,
        env_and_secrets_safe=env_and_secrets_safe,
        final_gate_ready=final_ready,
        blocking_failure_count=len(failures),
        blocking_failures=failures,
        live_order_executed=live_order,
        real_adapter_call_performed=adapter,
        telegram_real_send=telegram,
        auto_live_apply=auto_live,
    )
