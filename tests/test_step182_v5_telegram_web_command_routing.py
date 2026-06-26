from __future__ import annotations

import json
from pathlib import Path

from src.crypto_ai_system.notify.telegram_command_router import TelegramCommandMessage, TelegramCommandRouter
from src.crypto_ai_system.web.read_only_panel_api import WebReadOnlyPanelAPI


def test_telegram_command_router_routes_read_only_commands_without_send(tmp_path: Path):
    router = TelegramCommandRouter(root=tmp_path)
    result = router.route(TelegramCommandMessage(text="/health", chat_id="test", operator_id="tester"))
    assert result.status == "TELEGRAM_COMMAND_ROUTED_DRY_RUN"
    assert result.sent is False
    assert result.safety["telegram_real_send"] is False
    assert result.safety["live_order_executed"] is False
    assert "Status: OK" in result.response_text
    latest = json.loads((tmp_path / "storage" / "latest" / "telegram_command_route_latest.json").read_text())
    assert latest["sent"] is False


def test_telegram_control_commands_remain_safe(tmp_path: Path):
    router = TelegramCommandRouter(root=tmp_path)
    reduce_result = router.route("/reduce 50%")
    assert reduce_result.command_result["status"] == "COMMAND_ACCEPTED_DRY_RUN_BLOCKED"
    assert reduce_result.safety["live_mutation_performed"] is False

    kill_dry = router.route("/kill validation")
    assert kill_dry.command_result["status"] == "DRY_RUN_ONLY"
    assert not (tmp_path / "storage" / "latest" / "kill_switch_status.json").exists()

    kill_write = router.route(TelegramCommandMessage(text="/kill validation", write_allowed=True))
    assert kill_write.command_result["status"] == "KILL_SWITCH_ACTIVATED"
    assert (tmp_path / "storage" / "latest" / "kill_switch_status.json").exists()
    assert kill_write.safety["live_order_executed"] is False


def test_web_read_only_panel_api_get_routes_do_not_mutate(tmp_path: Path):
    api = WebReadOnlyPanelAPI(root=tmp_path)
    for path in ["/api/health", "/api/status", "/api/position", "/api/orders", "/api/feedback"]:
        response = api.handle_request(path, method="GET")
        assert response.status == "OK"
        assert response.safety["read_only"] is True
        assert response.safety["live_order_executed"] is False
        assert response.safety["live_order_mutation_performed"] is False
    dashboard = api.dashboard_payload()
    assert dashboard["status"] == "WEB_READ_ONLY_DASHBOARD_PAYLOAD_OK"
    assert dashboard["safety"]["read_only"] is True


def test_web_read_only_panel_blocks_mutating_methods(tmp_path: Path):
    api = WebReadOnlyPanelAPI(root=tmp_path)
    response = api.handle_request("/api/health", method="POST")
    assert response.status == "METHOD_NOT_ALLOWED_READ_ONLY_PANEL"
    assert response.safety["live_order_executed"] is False
