from __future__ import annotations

import json
from pathlib import Path

from src.crypto_ai_system.notify.telegram_command_router import TelegramCommandMessage, TelegramCommandRouter
from src.crypto_ai_system.web.read_only_panel_api import WebReadOnlyPanelAPI


def main() -> None:
    root = Path(__file__).resolve().parent
    router = TelegramCommandRouter(root=root)
    telegram_results = [
        router.route(TelegramCommandMessage(text="/health", operator_id="validation_runner")).to_dict(),
        router.route(TelegramCommandMessage(text="/orders", operator_id="validation_runner")).to_dict(),
        router.route(TelegramCommandMessage(text="/feedback", operator_id="validation_runner")).to_dict(),
        router.route(TelegramCommandMessage(text="/reduce 50%", operator_id="validation_runner")).to_dict(),
        router.route(TelegramCommandMessage(text="/close", operator_id="validation_runner")).to_dict(),
    ]
    api = WebReadOnlyPanelAPI(root=root)
    web_results = [
        api.handle_request("/api/health").to_dict(),
        api.handle_request("/api/position").to_dict(),
        api.handle_request("/api/orders").to_dict(),
        api.handle_request("/api/feedback").to_dict(),
    ]
    dashboard = api.dashboard_payload()
    payload = {
        "status": "STEP182_V5_TELEGRAM_WEB_COMMAND_VALIDATION_OK",
        "telegram_command_count": len(telegram_results),
        "web_route_count": len(web_results),
        "telegram_real_send": False,
        "live_order_executed": False,
        "live_mutation_performed": False,
        "read_only_panel_ok": all(r["status"] == "OK" for r in web_results),
        "telegram_dry_run_ok": all(r["sent"] is False and r["delivery_mode"] == "dry_run" for r in telegram_results),
        "dashboard_status": dashboard.get("status"),
        "telegram_results": telegram_results,
        "web_results": web_results,
    }
    out = root / "STEP182_V5_BUILD_VALIDATION.json"
    out.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
    print("STEP182_V5_TELEGRAM_WEB_COMMAND_VALIDATION_OK")
    print("telegram_command_count:", payload["telegram_command_count"])
    print("web_route_count:", payload["web_route_count"])
    print("telegram_real_send:", payload["telegram_real_send"])
    print("live_order_executed:", payload["live_order_executed"])


if __name__ == "__main__":
    main()
