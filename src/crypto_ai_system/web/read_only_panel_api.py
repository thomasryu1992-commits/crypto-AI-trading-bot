from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

from src.crypto_ai_system.operator_commands import OperatorCommandHandler, OperatorCommandRequest
from src.crypto_ai_system.operator_commands.read_only_panel import OperatorReadOnlyPanel


@dataclass
class WebPanelResponse:
    status: str
    path: str
    method: str
    data: Dict[str, Any] = field(default_factory=dict)
    safety: Dict[str, Any] = field(default_factory=dict)
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class WebReadOnlyPanelAPI:
    """Framework-free read-only web panel payload builder.

    This is not a live HTTP server. It provides deterministic endpoint payloads
    that can later be mounted into FastAPI/Flask or a static dashboard layer.
    """

    ROUTES = {
        "/api/health": "/health",
        "/api/status": "/status",
        "/api/position": "/position",
        "/api/orders": "/orders",
        "/api/feedback": "/feedback",
        "/api/incident": "/incident",
        "/api/venue-control": "__venue_control__",
        "/api/venue-control-incident": "__venue_control_incident__",
    }

    def __init__(self, root: str | Path = ".") -> None:
        self.root = Path(root)
        self.panel = OperatorReadOnlyPanel(self.root)
        self.handler = OperatorCommandHandler(self.root)
        self.latest_path = self.root / "storage" / "latest" / "web_read_only_panel_latest.json"

    def handle_request(self, path: str, method: str = "GET") -> WebPanelResponse:
        normalized_path = (path or "").strip().lower() or "/"
        normalized_method = (method or "GET").upper()
        safety = {
            "read_only": True,
            "live_order_executed": False,
            "real_adapter_call_performed": False,
            "live_order_mutation_performed": False,
            "telegram_real_send": False,
        }
        if normalized_method != "GET":
            response = WebPanelResponse(
                status="METHOD_NOT_ALLOWED_READ_ONLY_PANEL",
                path=normalized_path,
                method=normalized_method,
                data={"allowed_methods": ["GET"]},
                safety=safety,
            )
            self._write_latest(response)
            return response
        command = self.ROUTES.get(normalized_path)
        if not command:
            response = WebPanelResponse(
                status="NOT_FOUND",
                path=normalized_path,
                method=normalized_method,
                data={"available_routes": sorted(self.ROUTES.keys())},
                safety=safety,
            )
            self._write_latest(response)
            return response
        if command == "__venue_control__":
            response = WebPanelResponse(
                status="OK",
                path=normalized_path,
                method=normalized_method,
                data={"venue_control": self.panel.venue_control()},
                safety=safety,
            )
            self._write_latest(response)
            return response
        if command == "__venue_control_incident__":
            response = WebPanelResponse(
                status="OK",
                path=normalized_path,
                method=normalized_method,
                data={"venue_control_incident": self.panel.venue_control_incident()},
                safety=safety,
            )
            self._write_latest(response)
            return response
        result = self.handler.handle(OperatorCommandRequest(command=command, source="web_read_only_panel", dry_run=True, write_allowed=False))
        response = WebPanelResponse(
            status="OK",
            path=normalized_path,
            method=normalized_method,
            data={"command_result": result.to_dict(), "panel_payload": result.data},
            safety=safety,
        )
        self._write_latest(response)
        return response

    def dashboard_payload(self) -> Dict[str, Any]:
        payload = {
            "status": "WEB_READ_ONLY_DASHBOARD_PAYLOAD_OK",
            "health": self.panel.health(),
            "position": self.panel.position(),
            "orders": self.panel.orders(),
            "feedback": self.panel.feedback(),
            "incident": self.handler.handle(OperatorCommandRequest(command="/incident", source="web_read_only_panel", dry_run=True, write_allowed=False)).data,
            "venue_control": self.panel.venue_control(),
            "venue_control_incident": self.panel.venue_control_incident(),
            "safety": {
                "read_only": True,
                "live_order_executed": False,
                "live_mutation_performed": False,
                "telegram_real_send": False,
            },
        }
        out = self.root / "storage" / "latest" / "web_read_only_dashboard_payload.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
        return payload

    def _write_latest(self, response: WebPanelResponse) -> None:
        self.latest_path.parent.mkdir(parents=True, exist_ok=True)
        self.latest_path.write_text(json.dumps(response.to_dict(), indent=2, sort_keys=True), encoding="utf-8")
