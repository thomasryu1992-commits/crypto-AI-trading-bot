from __future__ import annotations

import json
from pathlib import Path

from src.crypto_ai_system.operator_commands import OperatorCommandHandler, OperatorCommandRequest


def test_read_only_operator_commands_do_not_mutate_live(tmp_path: Path):
    handler = OperatorCommandHandler(root=tmp_path)
    for command in ["/health", "/position", "/orders", "/feedback"]:
        result = handler.handle(OperatorCommandRequest(command=command))
        assert result.status == "OK"
        assert result.safety["live_order_executed"] is False
        assert result.safety["real_adapter_call_performed"] is False
        assert result.safety["telegram_real_send"] is False


def test_reduce_and_close_are_dry_run_only(tmp_path: Path):
    handler = OperatorCommandHandler(root=tmp_path)
    for command in ["/reduce", "/close"]:
        result = handler.handle(OperatorCommandRequest(command=command))
        assert result.status == "COMMAND_ACCEPTED_DRY_RUN_BLOCKED"
        assert result.data["live_mutation_performed"] is False
        assert result.safety["live_order_executed"] is False


def test_kill_switch_requires_write_allowed_for_local_flag(tmp_path: Path):
    handler = OperatorCommandHandler(root=tmp_path)
    dry = handler.handle(OperatorCommandRequest(command="/kill", write_allowed=False))
    assert dry.status == "DRY_RUN_ONLY"
    assert not (tmp_path / "storage" / "latest" / "kill_switch_status.json").exists()

    active = handler.handle(OperatorCommandRequest(command="/kill", write_allowed=True, args={"reason": "test"}))
    assert active.status == "KILL_SWITCH_ACTIVATED"
    payload = json.loads((tmp_path / "storage" / "latest" / "kill_switch_status.json").read_text())
    assert payload["kill_switch_active"] is True
    assert payload["reason"] == "test"
    assert active.safety["live_order_executed"] is False


def test_unsupported_command_is_blocked(tmp_path: Path):
    handler = OperatorCommandHandler(root=tmp_path)
    result = handler.handle("/unknown")
    assert result.status == "UNSUPPORTED_COMMAND"
    assert result.safety["live_order_executed"] is False
