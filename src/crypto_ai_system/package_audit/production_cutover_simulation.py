from __future__ import annotations

import json
import shutil
import tempfile
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

from .production_cutover_preflight import (
    DEFAULT_CUTOVER_CONFIRMATION_PHRASE,
    ProductionCutoverPreflightResult,
    run_production_cutover_preflight,
)

SIMULATION_ENV_TEMPLATE = """APP_ENV=production_simulation\nTRADING_MODE=paper\nDRY_RUN=true\nLIVE_TRADING_ENABLED=false\nALLOW_LIVE_TRADING=false\nENABLE_REAL_ORDERS=false\nENABLE_LIVE_ADAPTERS=false\nHOT_PATH_ALLOW_LIVE_EXECUTION=false\nTELEGRAM_ENABLED=false\nTELEGRAM_DELIVERY_MODE=dry_run\nTELEGRAM_SEND_APPROVED=false\nPRODUCTION_CUTOVER_ENABLED=false\nLIVE_CUTOVER_ALLOWED=false\nPRODUCTION_PREFLIGHT_MODE=simulation\n"""

SIMULATION_LOCAL_OVERRIDES = """# Step196 production cutover simulation fixture.\n# This file intentionally uses placeholder values and must never be used as a real live config.\ntrading:\n  mode: paper\n  allow_live_orders: false\nhot_path:\n  allow_live_execution: false\ntelegram:\n  enabled: false\n  delivery_mode: dry_run\n  bot_token: placeholder\n  chat_id: placeholder\nincident_response:\n  recovery_auto_execute: false\noperator_commands:\n  require_confirmation_for_control_commands: true\n  allowlist_file: config/operator_allowlist.json\nproduction_cutover:\n  simulation_mode: true\n  live_cutover_allowed: false\nvenue_credentials:\n  file: secrets/venue_credentials.json\n"""

SIMULATION_OPERATOR_ALLOWLIST = {
    "simulation_operator": {
        "role": "admin",
        "enabled": True,
        "note": "Step196 placeholder operator for production cutover simulation only.",
    }
}

SIMULATION_VENUE_CREDENTIALS = {
    "extended": {"api_key": "placeholder", "api_secret": "placeholder"},
    "hyperliquid": {"wallet_private_key": "placeholder"},
    "standx": {"auth_token": "placeholder"},
    "simulation_only": True,
}


@dataclass
class CutoverSimulationFixture:
    source_root: str
    fixture_root: str
    project_root: str
    created_local_only_files: List[str]
    placeholder_credentials_used: bool = True
    real_secrets_present: bool = False
    cleanup_requested: bool = False
    cleanup_performed: bool = False

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


@dataclass
class ProductionCutoverSimulationResult:
    status: str
    root: str
    fixture: Dict[str, object]
    preflight: Dict[str, object]
    preflight_status: str
    preflight_cutover_allowed: bool
    simulation_ready: bool
    actual_cutover_executed: bool
    actual_live_mode_enabled: bool
    cutover_not_applied: bool
    placeholder_credentials_used: bool
    real_secrets_present: bool
    local_only_fixture_created: bool
    cleanup_requested: bool
    cleanup_performed: bool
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


def _ignore_for_simulation_copy(_: str, names: List[str]) -> set[str]:
    ignored: set[str] = set()
    for name in names:
        if name in {".git", "__pycache__", ".pytest_cache", "dist", "storage", "data", "tests", "htmlcov"}:
            ignored.add(name)
        if name.endswith(".pyc") or name.endswith(".pyo"):
            ignored.add(name)
        if name.startswith("crypto_ai_system_step") and name.endswith(".zip"):
            ignored.add(name)
    return ignored


def _write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def create_production_cutover_simulation_fixture(
    source_root: str | Path,
    *,
    fixture_parent: str | Path | None = None,
) -> CutoverSimulationFixture:
    """Create a temporary production-like fixture with placeholder local-only inputs.

    The fixture proves that Step195 can reach the production preflight approval
    boundary when local-only files exist, but it never enables live order flags or
    writes real credentials into the project package.
    """
    source = Path(source_root).resolve()
    if fixture_parent is None:
        parent = Path(tempfile.mkdtemp(prefix="step196_cutover_sim_"))
    else:
        parent = Path(fixture_parent).resolve()
        parent.mkdir(parents=True, exist_ok=True)
        parent = Path(tempfile.mkdtemp(prefix="step196_cutover_sim_", dir=parent))

    project_root = parent / "crypto_ai_system_v5_cutover_simulation_project"
    shutil.copytree(source, project_root, ignore=_ignore_for_simulation_copy)

    created: list[str] = []
    local_files = {
        ".env": SIMULATION_ENV_TEMPLATE,
        "config/local_overrides.yaml": SIMULATION_LOCAL_OVERRIDES,
        "config/operator_allowlist.json": json.dumps(SIMULATION_OPERATOR_ALLOWLIST, indent=2, ensure_ascii=False),
        "secrets/venue_credentials.json": json.dumps(SIMULATION_VENUE_CREDENTIALS, indent=2, ensure_ascii=False),
        "secrets/telegram_bot_token.txt": "placeholder\n",
    }
    for rel, content in local_files.items():
        path = project_root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        created.append(rel)

    return CutoverSimulationFixture(
        source_root=source.as_posix(),
        fixture_root=parent.as_posix(),
        project_root=project_root.as_posix(),
        created_local_only_files=created,
    )


def cleanup_production_cutover_simulation_fixture(fixture: CutoverSimulationFixture) -> CutoverSimulationFixture:
    root = Path(fixture.fixture_root)
    if root.exists():
        shutil.rmtree(root)
    fixture.cleanup_performed = True
    return fixture


def run_production_cutover_simulation(
    root: str | Path,
    *,
    fixture_parent: str | Path | None = None,
    cleanup_fixture: bool = True,
    run_release_smoke: bool = False,
    run_safety_regression: bool = False,
    confirmation_phrase: str = DEFAULT_CUTOVER_CONFIRMATION_PHRASE,
) -> ProductionCutoverSimulationResult:
    """Simulate the production preflight approval boundary without applying cutover.

    `preflight_cutover_allowed=True` means the simulated local-only inputs and
    operator acknowledgement were sufficient for the Step195 gate. Step196 still
    reports `actual_cutover_executed=False` and never flips live execution flags.
    """
    fixture = create_production_cutover_simulation_fixture(root, fixture_parent=fixture_parent)
    fixture.cleanup_requested = cleanup_fixture
    project_root = Path(fixture.project_root)
    result: ProductionCutoverSimulationResult | None = None
    try:
        preflight = run_production_cutover_preflight(
            project_root,
            mode="production",
            release_zip=project_root / "dist" / "step196_simulated_release.zip",
            production_acknowledged=True,
            confirmation_phrase=confirmation_phrase,
            run_release_smoke=run_release_smoke,
            run_safety_regression=run_safety_regression,
        )
        simulation_ready = bool(preflight.cutover_allowed and preflight.status == "STEP195_PRODUCTION_CUTOVER_PREFLIGHT_READY")
        status = "STEP196_PRODUCTION_CUTOVER_SIMULATION_READY" if simulation_ready else "STEP196_PRODUCTION_CUTOVER_SIMULATION_BLOCKED"
        result = ProductionCutoverSimulationResult(
            status=status,
            root=Path(root).resolve().as_posix(),
            fixture=fixture.to_dict(),
            preflight=preflight.to_dict(),
            preflight_status=preflight.status,
            preflight_cutover_allowed=preflight.cutover_allowed,
            simulation_ready=simulation_ready,
            actual_cutover_executed=False,
            actual_live_mode_enabled=False,
            cutover_not_applied=True,
            placeholder_credentials_used=fixture.placeholder_credentials_used,
            real_secrets_present=fixture.real_secrets_present,
            local_only_fixture_created=all((project_root / rel).exists() for rel in fixture.created_local_only_files),
            cleanup_requested=cleanup_fixture,
            cleanup_performed=False,
        )
        return result
    finally:
        if cleanup_fixture:
            cleanup_production_cutover_simulation_fixture(fixture)
            if result is not None:
                result.cleanup_performed = fixture.cleanup_performed
                result.fixture["cleanup_performed"] = fixture.cleanup_performed

def write_production_cutover_simulation_result(result: ProductionCutoverSimulationResult, path: str | Path) -> Path:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
    return output


def render_production_cutover_simulation_report(result: ProductionCutoverSimulationResult) -> str:
    data = result.to_dict()
    preflight = data["preflight"]
    lines = [
        "# Step196 v5 Production Cutover Simulation Mode",
        "",
        "## Purpose",
        "Validate the production cutover path up to the approval boundary using placeholder local-only fixtures, without enabling live mode or executing cutover.",
        "",
        "## Result",
        f"- Status: `{data['status']}`",
        f"- Preflight status: `{data['preflight_status']}`",
        f"- Preflight cutover allowed: {data['preflight_cutover_allowed']}",
        f"- Simulation ready: {data['simulation_ready']}",
        f"- Actual cutover executed: {data['actual_cutover_executed']}",
        f"- Actual live mode enabled: {data['actual_live_mode_enabled']}",
        f"- Placeholder credentials used: {data['placeholder_credentials_used']}",
        f"- Real secrets present: {data['real_secrets_present']}",
        "",
        "## Preflight checks",
        f"- Passed checks: {preflight.get('passed_count')}/{preflight.get('check_count')}",
        f"- Blocking failures: {preflight.get('blocking_failure_count')}",
        f"- Runtime config status: `{preflight.get('runtime_config_status')}`",
        f"- Secrets policy status: `{preflight.get('secrets_policy_status')}`",
        f"- Release smoke status: `{preflight.get('release_smoke_status')}`",
        f"- Safety regression status: `{preflight.get('safety_regression_status')}`",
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
        "This is a simulation-only approval path. It proves that production-mode preflight can pass with local-only inputs, explicit acknowledgement, and the confirmation phrase, but it does not perform cutover or enable live trading.",
    ]
    return "\n".join(lines) + "\n"
