from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

from .access_control import OperatorAccessControl
from .command_audit import OperatorCommandAuditLogger
from .command_schema import (
    READ_ONLY_COMMANDS,
    SUPPORTED_COMMANDS,
    OperatorCommandRequest,
    OperatorCommandResult,
)
from .kill_switch import KillSwitchStore
from .read_only_panel import OperatorReadOnlyPanel
from .incident_runbook import IncidentRunbook
from .recovery_manager import RecoveryManager
from .venue_control import VenueControlStore


class OperatorCommandHandler:
    """Telegram/Web command handler for v5 operator layer.

    Step183 adds access control and audit logging while preserving the safety
    boundary from Step181/182: read-only commands never call live venue APIs;
    /reduce and /close remain dry-run only; /kill writes only a local flag when
    explicitly allowed and authorized.
    """

    def __init__(self, root: str | Path = ".", access_control: OperatorAccessControl | None = None, audit_logger: OperatorCommandAuditLogger | None = None) -> None:
        self.root = Path(root)
        self.panel = OperatorReadOnlyPanel(self.root)
        self.kill_store = KillSwitchStore(self.root)
        self.incident_runbook = IncidentRunbook(self.root)
        self.recovery_manager = RecoveryManager(self.root)
        self.venue_control = VenueControlStore(self.root)
        self.access_control = access_control or OperatorAccessControl(self.root)
        self.audit_logger = audit_logger or OperatorCommandAuditLogger(self.root)

    def handle(self, request: OperatorCommandRequest | str) -> OperatorCommandResult:
        if isinstance(request, str):
            request = OperatorCommandRequest(command=request)
        command = request.normalized_command()
        safety = {
            "live_order_executed": False,
            "live_order_requested": False,
            "real_adapter_call_performed": False,
            "telegram_real_send": False,
            "dry_run": request.dry_run,
            "access_control_applied": True,
            "command_audit_written": True,
        }
        if command not in SUPPORTED_COMMANDS:
            result = OperatorCommandResult(
                command=command,
                status="UNSUPPORTED_COMMAND",
                message=f"Unsupported operator command: {command}",
                safety=safety,
            )
            self._audit(request, result, access_decision=None)
            return result

        access_decision = self.access_control.evaluate(
            operator_id=request.operator_id,
            command=command,
            confirmation_phrase=request.confirmation_phrase,
        )
        safety["access_decision"] = access_decision.to_dict()
        if not access_decision.allowed:
            result = OperatorCommandResult(
                command=command,
                status="ACCESS_DENIED",
                message=f"Operator command denied: {access_decision.reason}",
                data={"access_decision": access_decision.to_dict()},
                safety=safety,
            )
            self._audit(request, result, access_decision=access_decision.to_dict())
            return result

        if command in READ_ONLY_COMMANDS:
            result = self._handle_read_only(command, safety)
        else:
            result = self._handle_control(command, request, safety)
        result.audit_event = self._audit(request, result, access_decision=access_decision.to_dict())
        return result

    def _handle_read_only(self, command: str, safety: Dict[str, Any]) -> OperatorCommandResult:
        if command in {"/health", "/status"}:
            data = self.panel.health()
            return OperatorCommandResult(command=command, status="OK", message="System health snapshot generated.", data=data, safety=safety)
        if command == "/position":
            data = self.panel.position()
            return OperatorCommandResult(command=command, status="OK", message="Position snapshot generated in read-only mode.", data=data, safety=safety)
        if command == "/orders":
            data = self.panel.orders()
            return OperatorCommandResult(command=command, status="OK", message="Order lifecycle snapshot generated in read-only mode.", data=data, safety=safety)
        if command == "/feedback":
            data = self.panel.feedback()
            return OperatorCommandResult(command=command, status="OK", message="Feedback snapshot generated in read-only mode.", data=data, safety=safety)
        if command == "/incident":
            data = self.incident_runbook.diagnose()
            return OperatorCommandResult(command=command, status="OK", message="Incident runbook diagnosis generated in read-only mode.", data=data, safety=safety)
        return OperatorCommandResult(command=command, status="UNHANDLED", message="No handler registered.", safety=safety)

    def _handle_control(self, command: str, request: OperatorCommandRequest, safety: Dict[str, Any]) -> OperatorCommandResult:
        if command == "/kill":
            if not request.write_allowed:
                return OperatorCommandResult(
                    command=command,
                    status="DRY_RUN_ONLY",
                    message="Kill switch command validated but not written because write_allowed=false.",
                    data={"would_activate_kill_switch": True},
                    safety=safety,
                )
            payload = self.kill_store.activate(str(request.args.get("reason", "operator_requested")), request.operator_id)
            return OperatorCommandResult(
                command=command,
                status="KILL_SWITCH_ACTIVATED",
                message="Local kill switch flag activated. Live order execution remains disabled.",
                data=payload,
                safety=safety,
            )
        if command in {"/reduce", "/close"}:
            return OperatorCommandResult(
                command=command,
                status="COMMAND_ACCEPTED_DRY_RUN_BLOCKED",
                message=f"{command} is accepted for audit but live mutation is disabled in Step184.",
                data={"requested_action": command.strip("/"), "live_mutation_performed": False},
                safety=safety,
            )
        if command == "/recover":
            if not request.write_allowed:
                plan = self.recovery_manager.build_plan(str(request.args.get("reason", "dry_run_recovery_plan")))
                return OperatorCommandResult(
                    command=command,
                    status="RECOVERY_PLAN_DRY_RUN",
                    message="Recovery plan generated. No recovery action was auto-executed because write_allowed=false.",
                    data=plan,
                    safety=safety,
                )
            plan = self.recovery_manager.build_plan(str(request.args.get("reason", "operator_requested")))
            return OperatorCommandResult(
                command=command,
                status="RECOVERY_PLAN_CREATED",
                message="Recovery plan created. Actions require separate operator execution.",
                data=plan,
                safety=safety,
            )
        if command == "/resume":
            if not request.write_allowed:
                return OperatorCommandResult(
                    command=command,
                    status="RESUME_DRY_RUN_ONLY",
                    message="Resume command validated but no local flag was changed because write_allowed=false.",
                    data={"would_clear_local_kill_switch": True, "live_adapters_enabled": False},
                    safety=safety,
                )
            payload = self.recovery_manager.resume(operator_id=request.operator_id, reason=str(request.args.get("reason", "operator_requested")))
            return OperatorCommandResult(
                command=command,
                status="LOCAL_RESUME_FLAG_SET",
                message="Local resume flag set. Live adapters remain disabled until production cutover approval.",
                data=payload,
                safety=safety,
            )
        if command in {"/disable-venue", "/enable-venue"}:
            venue = self._extract_venue(request)
            if not venue:
                return OperatorCommandResult(
                    command=command,
                    status="VENUE_REQUIRED",
                    message="Venue argument is required. Supported venues: extended, hyperliquid, standx.",
                    data={"supported_venues": ["extended", "hyperliquid", "standx"]},
                    safety=safety,
                )
            if not request.write_allowed:
                return OperatorCommandResult(
                    command=command,
                    status="VENUE_CONTROL_DRY_RUN_ONLY",
                    message=f"{command} validated for {venue}, but local venue control was not changed because write_allowed=false.",
                    data={"venue": venue, "would_write_local_control_flag": True},
                    safety=safety,
                )
            try:
                if command == "/disable-venue":
                    payload = self.venue_control.disable(venue, str(request.args.get("reason", "operator_requested")), request.operator_id)
                    status = "VENUE_DISABLED_LOCAL"
                    msg = f"Venue {venue} disabled locally. No live adapter call performed."
                else:
                    payload = self.venue_control.enable(venue, str(request.args.get("reason", "operator_requested")), request.operator_id)
                    status = "VENUE_ENABLED_LOCAL"
                    msg = f"Venue {venue} enabled locally. No live adapter call performed."
                return OperatorCommandResult(command=command, status=status, message=msg, data=payload, safety=safety)
            except ValueError as exc:
                return OperatorCommandResult(
                    command=command,
                    status="UNSUPPORTED_VENUE",
                    message=str(exc),
                    data={"supported_venues": ["extended", "hyperliquid", "standx"]},
                    safety=safety,
                )
        return OperatorCommandResult(command=command, status="CONTROL_COMMAND_BLOCKED", message="Control command blocked.", safety=safety)

    def _extract_venue(self, request: OperatorCommandRequest) -> str | None:
        venue = request.args.get("venue") or request.args.get("target_venue")
        if venue:
            return str(venue).strip().lower()
        raw = str(request.args.get("raw_args", "") or "").strip()
        tokens = [t for t in raw.split() if t and not t.startswith("CONFIRM_")]
        # If a confirmation phrase was parsed separately, Telegram router may put the
        # remaining text into reason. Prefer the first supported-looking token.
        for token in tokens:
            lowered = token.strip().lower().replace("_", "-")
            if lowered in {"extended", "hyperliquid", "hyper", "standx"}:
                return lowered
        reason = str(request.args.get("reason", "") or "").strip()
        for token in reason.split():
            lowered = token.strip().lower().replace("_", "-")
            if lowered in {"extended", "hyperliquid", "hyper", "standx"}:
                return lowered
        return None

    def _audit(self, request: OperatorCommandRequest, result: OperatorCommandResult, access_decision: Dict[str, Any] | None = None) -> Dict[str, Any]:
        return self.audit_logger.append({
            "operator_id": request.operator_id,
            "command": result.command,
            "status": result.status,
            "source": request.source,
            "dry_run": request.dry_run,
            "write_allowed": request.write_allowed,
            "request_id": request.request_id,
            "access_decision": access_decision,
            "live_order_executed": False,
            "real_adapter_call_performed": False,
        })
