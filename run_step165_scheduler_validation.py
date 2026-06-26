from scripts.common import bootstrap
ROOT = bootstrap()

from pathlib import Path
from tempfile import TemporaryDirectory

from notify.telegram_dry_run import deliver_daily_telegram_report
from scheduler.daily_scheduler import build_scheduler_health, write_scheduler_plan


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        storage = Path(tmp) / "storage"
        storage.mkdir(parents=True, exist_ok=True)
        (storage / "telegram_daily_report_message.txt").write_text("BTC Daily Report\nRisk Level: reduced", encoding="utf-8")
        delivery = deliver_daily_telegram_report(storage_dir=storage, mode="dry_run")
        plan = write_scheduler_plan(storage_dir=storage, project_root=ROOT, daily_time="09:00", enabled=False)
        for rel in [
            "latest/research_signal.json",
            "latest/trading_cycle_result.json",
            "latest/permission_gate_audit_latest.json",
            "latest/paper_risk_level_report.json",
            "latest/daily_operation_result.json",
        ]:
            path = storage / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("{}", encoding="utf-8")
        health = build_scheduler_health(storage_dir=storage, operation_result={"status": "OK", "steps": []})
        assert delivery["status"] == "DRY_RUN_READY"
        assert plan["command"]
        assert health["status"] == "HEALTHY"
    print("STEP165_SCHEDULER_VALIDATION_OK")
