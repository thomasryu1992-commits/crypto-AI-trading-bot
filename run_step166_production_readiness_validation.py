from scripts.common import bootstrap
ROOT = bootstrap()

from pathlib import Path
from tempfile import TemporaryDirectory

from scheduler.production_readiness import (
    check_telegram_message_quality,
    run_production_readiness_check,
)


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        storage = Path(tmp) / "storage"
        latest = storage / "latest"
        latest.mkdir(parents=True, exist_ok=True)
        for rel in [
            "latest/research_signal.json",
            "latest/trading_cycle_result.json",
            "latest/permission_gate_audit_latest.json",
            "latest/paper_risk_level_report.json",
            "latest/telegram_delivery_latest.json",
            "latest/scheduler_health_result.json",
            "latest/daily_operation_result.json",
        ]:
            path = storage / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            payload = '{"status":"HEALTHY"}' if rel == "latest/scheduler_health_result.json" else '{"status":"OK"}'
            path.write_text(payload, encoding="utf-8")
        (storage / "telegram_daily_report_message.txt").write_text(
            "Crypto AI Daily Report\n[Trade Permission]\nRisk Level: normal\nAllow New Position: Yes\nPaper Risk Report: ready\nScheduler Health: healthy\n",
            encoding="utf-8",
        )
        quality = check_telegram_message_quality(storage_dir=storage, min_length=40)
        assert quality["status"] == "OK"
        readiness = run_production_readiness_check(
            storage_dir=storage,
            operation_result={"status": "OK", "steps": []},
        )
        assert readiness["status"] == "READY"
        assert readiness["recovery_plan"]["status"] == "NO_ACTION_REQUIRED"
        assert (latest / "production_readiness_result.json").exists()
        assert (latest / "scheduler_failure_alert_payload.json").exists()
    print("STEP166_PRODUCTION_READINESS_VALIDATION_OK")
