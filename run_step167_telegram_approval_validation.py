from scripts.common import bootstrap
ROOT = bootstrap()

import os
from pathlib import Path
from tempfile import TemporaryDirectory

from notify.telegram_dry_run import deliver_daily_telegram_report
from notify.telegram_send_approval import build_telegram_send_approval_status


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        storage = Path(tmp) / "storage"
        latest = storage / "latest"
        latest.mkdir(parents=True, exist_ok=True)
        (storage / "telegram_daily_report_message.txt").write_text(
            "Crypto AI Daily Report\n[Trade Permission]\nRisk Level: normal\n",
            encoding="utf-8",
        )
        (latest / "production_readiness_result.json").write_text('{"status":"READY"}', encoding="utf-8")

        os.environ["TELEGRAM_DELIVERY_MODE"] = "send"
        os.environ["TELEGRAM_ENABLED"] = "true"
        os.environ["TELEGRAM_BOT_TOKEN"] = "123456:TEST_TOKEN"
        os.environ["TELEGRAM_CHAT_ID"] = "123456789"
        os.environ["TELEGRAM_SEND_APPROVED"] = "false"
        os.environ["TELEGRAM_SEND_APPROVAL_REQUIRED_PHRASE"] = "APPROVE_TELEGRAM_SEND"
        os.environ["TELEGRAM_SEND_APPROVAL_PHRASE"] = ""

        blocked = deliver_daily_telegram_report(storage_dir=storage, mode="send")
        assert blocked["status"] == "SEND_BLOCKED_BY_APPROVAL_GATE"
        assert blocked["sent"] is False

        os.environ["TELEGRAM_SEND_APPROVED"] = "true"
        os.environ["TELEGRAM_SEND_APPROVAL_PHRASE"] = "APPROVE_TELEGRAM_SEND"
        approved = build_telegram_send_approval_status(storage_dir=storage, requested_mode="send")
        assert approved["approved"] is True
        assert (latest / "telegram_send_approval_status.json").exists()

    print("STEP167_TELEGRAM_APPROVAL_VALIDATION_OK")
