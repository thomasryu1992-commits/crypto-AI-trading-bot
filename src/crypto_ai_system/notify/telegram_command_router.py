from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List

from src.crypto_ai_system.operator_commands import OperatorCommandHandler, OperatorCommandRequest
from src.crypto_ai_system.operator_commands.command_schema import SUPPORTED_COMMANDS


@dataclass
class TelegramCommandMessage:
    text: str
    chat_id: str = "dry_run_chat"
    operator_id: str = "telegram_operator"
    message_id: str | None = None
    dry_run: bool = True
    write_allowed: bool = False
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class TelegramCommandRouteResult:
    status: str
    command: str
    response_text: str
    sent: bool
    delivery_mode: str
    command_result: Dict[str, Any]
    safety: Dict[str, Any]
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class TelegramCommandRouter:
    """Dry-run Telegram command router for v5 operator commands.

    This router intentionally does not send Telegram messages. It converts inbound
    Telegram-style text to OperatorCommandRequest, calls the safe command handler,
    and writes an audit-ready dry-run result that a real Telegram adapter can use
    later after approval gates are added.
    """

    def __init__(self, root: str | Path = ".", handler: OperatorCommandHandler | None = None) -> None:
        self.root = Path(root)
        self.handler = handler or OperatorCommandHandler(self.root)
        self.audit_path = self.root / "data" / "events" / "telegram_command_router_audit.jsonl"
        self.latest_path = self.root / "storage" / "latest" / "telegram_command_route_latest.json"

    def parse_command(self, text: str) -> tuple[str, Dict[str, Any]]:
        raw = (text or "").strip()
        if not raw:
            return "/", {}
        parts = raw.split()
        command = parts[0].strip().lower()
        if not command.startswith("/"):
            command = f"/{command}"
        args: Dict[str, Any] = {}
        if len(parts) > 1:
            args["raw_args"] = " ".join(parts[1:])
            if parts[1].isupper() or parts[1].startswith("CONFIRM_"):
                args["confirmation_phrase"] = parts[1]
                if len(parts) > 2:
                    args["reason"] = " ".join(parts[2:])
            # Convenience parsing for `/kill reason here`.
            if command == "/kill" and "reason" not in args:
                args["reason"] = " ".join(parts[1:])
            if command in {"/disable-venue", "/enable-venue"}:
                for token in parts[1:]:
                    lowered = token.strip().lower().replace("_", "-")
                    if lowered in {"extended", "hyperliquid", "hyper", "standx"}:
                        args["venue"] = lowered
                        break
            if command in {"/recover", "/resume"} and "reason" not in args and len(parts) > 1:
                args["reason"] = " ".join(p for p in parts[1:] if not p.startswith("CONFIRM_"))
        return command, args

    def route(self, message: TelegramCommandMessage | str) -> TelegramCommandRouteResult:
        if isinstance(message, str):
            message = TelegramCommandMessage(text=message)
        command, args = self.parse_command(message.text)
        if command not in SUPPORTED_COMMANDS:
            request = OperatorCommandRequest(
                command=command,
                args=args,
                source="telegram_command_router_dry_run",
                operator_id=message.operator_id,
                dry_run=True,
                write_allowed=False,
                confirmation_phrase=args.get("confirmation_phrase"),
                request_id=message.message_id,
            )
        else:
            # Telegram control commands remain dry-run by default. The only local
            # write currently allowed is /kill when the caller explicitly sets
            # write_allowed=True; reduce/close still never call live adapters.
            request = OperatorCommandRequest(
                command=command,
                args=args,
                source="telegram_command_router_dry_run",
                operator_id=message.operator_id,
                dry_run=message.dry_run,
                write_allowed=bool(message.write_allowed and command in {"/kill", "/recover", "/resume", "/disable-venue", "/enable-venue"}),
                confirmation_phrase=args.get("confirmation_phrase"),
                request_id=message.message_id,
            )
        command_result = self.handler.handle(request)
        response_text = self.format_response(command_result.to_dict())
        safety = {
            "telegram_real_send": False,
            "live_order_executed": False,
            "real_adapter_call_performed": False,
            "live_mutation_performed": False,
            "dry_run": True,
        }
        route_result = TelegramCommandRouteResult(
            status="TELEGRAM_COMMAND_ROUTED_DRY_RUN",
            command=command,
            response_text=response_text,
            sent=False,
            delivery_mode="dry_run",
            command_result=command_result.to_dict(),
            safety=safety,
        )
        self._write_result(route_result)
        return route_result

    def route_many(self, messages: Iterable[TelegramCommandMessage | str]) -> List[TelegramCommandRouteResult]:
        return [self.route(m) for m in messages]

    def format_response(self, result: Dict[str, Any]) -> str:
        command = result.get("command", "unknown")
        status = result.get("status", "UNKNOWN")
        message = result.get("message", "")
        data = result.get("data") or {}
        lines = [f"[Operator Command] {command}", f"Status: {status}"]
        if message:
            lines.append(f"Message: {message}")
        if command in {"/health", "/status"} and isinstance(data, dict):
            lines.extend([
                "",
                "[Health]",
                f"Readiness: {data.get('readiness_status', 'UNKNOWN')}",
                f"Cutover: {data.get('cutover_status', 'UNKNOWN')}",
                f"Daily Operation: {data.get('daily_operation_status', 'UNKNOWN')}",
                f"Kill Switch: {data.get('kill_switch_active', False)}",
            ])
        elif command == "/feedback" and isinstance(data, dict):
            lines.extend([
                "",
                "[Feedback]",
                f"Report Available: {data.get('report_available', False)}",
            ])
        elif command == "/incident" and isinstance(data, dict):
            lines.extend([
                "",
                "[Incident]",
                f"Status: {data.get('status', 'UNKNOWN')}",
                f"Findings: {data.get('finding_count', 0)}",
            ])
        elif command in {"/recover", "/resume", "/disable-venue", "/enable-venue"} and isinstance(data, dict):
            lines.extend([
                "",
                "[Recovery / Control]",
                f"Status: {status}",
                "Live Mutation: False",
            ])
        lines.extend(["", "Safety: dry-run / no live order / no real Telegram send"])
        return "\n".join(lines)

    def _write_result(self, result: TelegramCommandRouteResult) -> None:
        payload = result.to_dict()
        self.latest_path.parent.mkdir(parents=True, exist_ok=True)
        self.latest_path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
        self.audit_path.parent.mkdir(parents=True, exist_ok=True)
        with self.audit_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(payload, sort_keys=True) + "\n")
