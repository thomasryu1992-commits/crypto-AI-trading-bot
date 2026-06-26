from __future__ import annotations

from pathlib import Path

from notify.telegram_dry_run import deliver_daily_telegram_report
from notify.telegram_send_approval import build_telegram_send_approval_status
from scheduler.production_cutover import build_production_cutover_checklist


def _ready_storage(storage: Path) -> None:
    latest = storage / "latest"
    latest.mkdir(parents=True, exist_ok=True)
    (latest / "production_readiness_result.json").write_text('{"status":"READY"}', encoding="utf-8")
    (latest / "daily_operation_result.json").write_text('{"status":"OK"}', encoding="utf-8")
    (latest / "scheduler_health_result.json").write_text('{"status":"HEALTHY"}', encoding="utf-8")
    (latest / "telegram_delivery_latest.json").write_text('{"status":"DRY_RUN_READY","delivery_mode":"dry_run"}', encoding="utf-8")
    (storage / "telegram_daily_report_message.txt").write_text(
        "Crypto AI Daily Report\n[Trade Permission]\nRisk Level: normal\nAllow New Position: Yes\n",
        encoding="utf-8",
    )


def test_step167_telegram_send_approval_blocks_without_manual_phrase(tmp_path: Path, monkeypatch) -> None:
    storage = tmp_path / "storage"
    _ready_storage(storage)
    monkeypatch.setenv("TELEGRAM_ENABLED", "true")
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123456:TEST_TOKEN")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "123456789")
    monkeypatch.setenv("TELEGRAM_SEND_APPROVED", "true")
    monkeypatch.setenv("TELEGRAM_SEND_APPROVAL_REQUIRED_PHRASE", "APPROVE_TELEGRAM_SEND")
    monkeypatch.setenv("TELEGRAM_SEND_APPROVAL_PHRASE", "WRONG")

    status = build_telegram_send_approval_status(storage_dir=storage, requested_mode="send")
    assert status["approved"] is False
    assert "approval_phrase_matches" in status["missing_requirements"]


def test_step167_telegram_send_approval_passes_with_all_requirements(tmp_path: Path, monkeypatch) -> None:
    storage = tmp_path / "storage"
    _ready_storage(storage)
    monkeypatch.setenv("TELEGRAM_ENABLED", "true")
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123456:TEST_TOKEN")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "123456789")
    monkeypatch.setenv("TELEGRAM_SEND_APPROVED", "true")
    monkeypatch.setenv("TELEGRAM_SEND_APPROVAL_REQUIRED_PHRASE", "APPROVE_TELEGRAM_SEND")
    monkeypatch.setenv("TELEGRAM_SEND_APPROVAL_PHRASE", "APPROVE_TELEGRAM_SEND")

    status = build_telegram_send_approval_status(storage_dir=storage, requested_mode="send")
    assert status["approved"] is True
    assert status["missing_requirements"] == []
    assert (storage / "latest" / "telegram_send_approval_status.json").exists()


def test_step167_send_mode_is_blocked_before_network_without_approval(tmp_path: Path, monkeypatch) -> None:
    storage = tmp_path / "storage"
    _ready_storage(storage)
    monkeypatch.setenv("TELEGRAM_ENABLED", "true")
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123456:TEST_TOKEN")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "123456789")
    monkeypatch.setenv("TELEGRAM_SEND_APPROVED", "false")

    result = deliver_daily_telegram_report(storage_dir=storage, mode="send")
    assert result["status"] == "SEND_BLOCKED_BY_APPROVAL_GATE"
    assert result["sent"] is False
    assert result["ok"] is True


def test_step167_production_cutover_checklist_not_ready_without_approval(tmp_path: Path, monkeypatch) -> None:
    storage = tmp_path / "storage"
    _ready_storage(storage)
    monkeypatch.setenv("TELEGRAM_ENABLED", "true")
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123456:TEST_TOKEN")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "123456789")
    monkeypatch.setenv("TELEGRAM_SEND_APPROVED", "false")

    checklist = build_production_cutover_checklist(storage_dir=storage, target="telegram_send")
    assert checklist["ready"] is False
    assert checklist["status"] == "NOT_READY"
    assert any(item["name"] == "telegram_send_approval_ready" for item in checklist["required_failures"])


def test_step167_production_cutover_checklist_ready_with_approval(tmp_path: Path, monkeypatch) -> None:
    storage = tmp_path / "storage"
    _ready_storage(storage)
    monkeypatch.setenv("TELEGRAM_ENABLED", "true")
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123456:TEST_TOKEN")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "123456789")
    monkeypatch.setenv("TELEGRAM_SEND_APPROVED", "true")
    monkeypatch.setenv("TELEGRAM_SEND_APPROVAL_REQUIRED_PHRASE", "APPROVE_TELEGRAM_SEND")
    monkeypatch.setenv("TELEGRAM_SEND_APPROVAL_PHRASE", "APPROVE_TELEGRAM_SEND")
    monkeypatch.setenv("PRODUCTION_CUTOVER_ALLOW_LOCAL_MODE", "true")

    checklist = build_production_cutover_checklist(storage_dir=storage, target="telegram_send")
    assert checklist["ready"] is True
    assert checklist["status"] in {"READY_FOR_CUTOVER", "READY_WITH_WARNINGS"}
    assert (storage / "latest" / "production_cutover_checklist.json").exists()
