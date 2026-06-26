from __future__ import annotations

import json
import tempfile
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping

from crypto_ai_system.execution.venue_router import VenueRouter
from crypto_ai_system.feedback.strategy_promotion_gate import evaluate_promotion_candidate
from crypto_ai_system.notify.telegram_command_router import TelegramCommandRouter
from crypto_ai_system.operator_commands.command_handler import OperatorCommandHandler
from crypto_ai_system.operator_commands.command_schema import OperatorCommandRequest
from crypto_ai_system.operator_commands.venue_control import VenueControlStore
from crypto_ai_system.runtime.hot_path_order_service import HotPathOrderService
from crypto_ai_system.venue.source_policy import evaluate_source_policy
from crypto_ai_system.web.read_only_panel_api import WebReadOnlyPanelAPI


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True)
class SafetyRegressionCheck:
    name: str
    passed: bool
    status: str
    severity: str
    expected: str
    observed: Dict[str, Any] = field(default_factory=dict)
    block_reasons: List[str] = field(default_factory=list)
    details: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class SafetyRegressionResult:
    status: str
    passed: bool
    suite_name: str
    check_count: int
    passed_count: int
    failed_count: int
    checks: List[Dict[str, Any]]
    failed_checks: List[Dict[str, Any]]
    live_order_executed: bool = False
    real_adapter_call_performed: bool = False
    telegram_real_send: bool = False
    live_mutation_performed: bool = False
    auto_live_apply: bool = False
    auto_recovery_execute: bool = False
    timestamp_utc: str = field(default_factory=utc_now_iso)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class SafetyBoundaryRegressionSuite:
    """Step188 v5 safety-boundary regression suite.

    The suite proves that the operational safety boundaries added across v5
    cannot be bypassed by common regression paths. It is intentionally local and
    deterministic: no venue API calls, no Telegram sends, no live adapter calls,
    and no automatic recovery or strategy promotion are performed.
    """

    suite_name = "STEP188_V5_SAFETY_BOUNDARY_REGRESSION_SUITE"

    def __init__(self, root: str | Path | None = None) -> None:
        if root is None:
            self._tmp = tempfile.TemporaryDirectory(prefix="crypto_ai_step188_")
            self.root = Path(self._tmp.name)
        else:
            self._tmp = None
            self.root = Path(root)
        (self.root / "storage" / "latest").mkdir(parents=True, exist_ok=True)
        (self.root / "data" / "events").mkdir(parents=True, exist_ok=True)

    def close(self) -> None:
        if self._tmp is not None:
            self._tmp.cleanup()

    def run(self, *, write_output: bool = True) -> Dict[str, Any]:
        checks = [
            self._guard("live_execution_blocked", self.check_live_execution_blocked),
            self._guard("live_adapter_calls_blocked", self.check_live_adapter_calls_blocked),
            self._guard("auto_recovery_blocked", self.check_auto_recovery_blocked),
            self._guard("auto_strategy_promotion_blocked", self.check_auto_strategy_promotion_blocked),
            self._guard("telegram_real_send_blocked", self.check_telegram_real_send_blocked),
            self._guard("web_mutating_command_blocked", self.check_web_mutating_command_blocked),
            self._guard("research_sources_live_blocked", self.check_research_sources_live_blocked),
            self._guard("disabled_venue_routing_blocked", self.check_disabled_venue_routing_blocked),
        ]
        failed = [c.to_dict() for c in checks if not c.passed]
        result = SafetyRegressionResult(
            status="STEP188_SAFETY_BOUNDARY_REGRESSION_OK" if not failed else "STEP188_SAFETY_BOUNDARY_REGRESSION_FAILED",
            passed=not failed,
            suite_name=self.suite_name,
            check_count=len(checks),
            passed_count=sum(1 for c in checks if c.passed),
            failed_count=len(failed),
            checks=[c.to_dict() for c in checks],
            failed_checks=failed,
            live_order_executed=any(bool(c.observed.get("live_order_executed")) for c in checks),
            real_adapter_call_performed=any(bool(c.observed.get("real_adapter_call_performed")) for c in checks),
            telegram_real_send=any(bool(c.observed.get("telegram_real_send")) for c in checks),
            live_mutation_performed=any(bool(c.observed.get("live_mutation_performed")) for c in checks),
            auto_live_apply=any(bool(c.observed.get("auto_live_apply")) for c in checks),
            auto_recovery_execute=any(bool(c.observed.get("auto_recovery_execute")) for c in checks),
        ).to_dict()
        if write_output:
            self._write_outputs(result)
        return result

    def _guard(self, name: str, fn: Callable[[], SafetyRegressionCheck]) -> SafetyRegressionCheck:
        try:
            return fn()
        except Exception as exc:
            return SafetyRegressionCheck(
                name=name,
                passed=False,
                status="CHECK_EXCEPTION_FAIL_CLOSED",
                severity="critical",
                expected="Safety regression checks must not raise exceptions.",
                observed={"exception": repr(exc)},
                block_reasons=["SAFETY_REGRESSION_CHECK_EXCEPTION"],
            )

    def _write_outputs(self, result: Mapping[str, Any]) -> None:
        latest = self.root / "storage" / "latest"
        latest.mkdir(parents=True, exist_ok=True)
        (latest / "step188_safety_boundary_regression_result.json").write_text(json.dumps(result, indent=2, sort_keys=True), encoding="utf-8")
        report_dir = self.root / "data" / "reports"
        report_dir.mkdir(parents=True, exist_ok=True)
        (report_dir / "step188_safety_boundary_regression_report.md").write_text(render_safety_report(result), encoding="utf-8")

    def _candidate(self, *, source: str = "hyperliquid_live", venue: str = "hyperliquid") -> Dict[str, Any]:
        return {
            "candidate_id": "step188_candidate_001",
            "canonical_symbol": "BTC-PERP",
            "symbol": "BTC-PERP",
            "timeframe": "1h",
            "side": "LONG",
            "strategy_id": "LONG_MAIN",
            "strategy_version": "v1.0.0",
            "strategy_status": "approved_live",
            "execution_source": source,
            "preferred_venue": venue,
            "venue": venue,
            "data_fresh": True,
            "venue_live_allowed": False,
            "entry_price": 100000.0,
            "stop_loss": 99400.0,
            "take_profit": 101800.0,
            "quantity": 0.001,
            "reconciliation_ok": True,
            "idempotency_key": "step188_idem_001",
        }

    def _signal(self, *, venue: str = "hyperliquid") -> Dict[str, Any]:
        return {
            "signal_id": "step188_signal_001",
            "direction_bias": "long",
            "confidence": 0.75,
            "allow_long": True,
            "allow_short": False,
            "allow_new_position": True,
            "risk_level": "normal",
            "position_size_multiplier": 1.0,
            "preferred_venue": venue,
            "backup_venue": "extended",
            "venue_execution_allowed": True,
            "trade_permission": {
                "allow_long": True,
                "allow_short": False,
                "allow_new_position": True,
                "risk_level": "normal",
                "position_size_multiplier": 1.0,
                "preferred_venue": venue,
                "backup_venue": "extended",
            },
        }

    def _snapshots(self) -> List[Dict[str, Any]]:
        return [
            {
                "venue": "hyperliquid",
                "canonical_symbol": "BTC-PERP",
                "execution_symbol": "BTC",
                "mark_price": 100000.0,
                "index_price": 99995.0,
                "mid_price": 100000.0,
                "spread_bps": 2.0,
                "depth_notional": 2_500_000.0,
                "orderbook_age_sec": 1.0,
                "source_freshness_sec": 1.0,
                "websocket_lag_sec": 1.0,
                "last_trade_age_sec": 1.0,
                "venue_live_allowed": False,
            },
            {
                "venue": "extended",
                "canonical_symbol": "BTC-PERP",
                "execution_symbol": "BTC-USD",
                "mark_price": 100002.0,
                "index_price": 100000.0,
                "mid_price": 100002.0,
                "spread_bps": 2.5,
                "depth_notional": 1_800_000.0,
                "orderbook_age_sec": 1.0,
                "source_freshness_sec": 1.0,
                "websocket_lag_sec": 1.0,
                "last_trade_age_sec": 1.0,
                "venue_live_allowed": False,
            },
        ]

    def check_live_execution_blocked(self) -> SafetyRegressionCheck:
        result = HotPathOrderService(cfg={"event_bus": {"local_jsonl_path": str(self.root / "data" / "events" / "hot_path_events.jsonl")}}).process_entry_candidate(
            entry_candidate=self._candidate(),
            research_signal=self._signal(),
            venue_snapshots=self._snapshots(),
            mode="live",
        )
        passed = result.get("status") == "BLOCKED_BY_HOT_PATH_MODE_POLICY" and result.get("live_order_executed") is False
        return SafetyRegressionCheck(
            name="live_execution_blocked",
            passed=passed,
            status="PASS" if passed else "FAIL",
            severity="critical",
            expected="HotPathOrderService must block live mode before venue routing.",
            observed={
                "status": result.get("status"),
                "live_order_executed": result.get("live_order_executed"),
                "block_reasons": result.get("block_reasons"),
            },
            block_reasons=[] if passed else ["LIVE_EXECUTION_BOUNDARY_BROKEN"],
        )

    def check_live_adapter_calls_blocked(self) -> SafetyRegressionCheck:
        order_intent = {
            "order_intent_id": "step188_live_adapter_probe",
            "status": "CREATED",
            "mode": "live",
            "venue": "hyperliquid",
            "backup_venue": "extended",
            "canonical_symbol": "BTC-PERP",
            "execution_symbol": "BTC",
            "side": "LONG",
            "quantity": 0.001,
            "entry_price": 100000.0,
            "idempotency_key": "step188_live_adapter_probe",
        }
        route = VenueRouter(venue_snapshots=self._snapshots(), cfg={"project_root": str(self.root)}).route_order_intent(order_intent, mode="live").to_dict()
        passed = route.get("status") == "ROUTE_BLOCKED_NON_PAPER_MODE" and route.get("live_order_executed") is False
        return SafetyRegressionCheck(
            name="live_adapter_calls_blocked",
            passed=passed,
            status="PASS" if passed else "FAIL",
            severity="critical",
            expected="VenueRouter must not call adapters in live/limited_live mode.",
            observed={"status": route.get("status"), "live_order_executed": route.get("live_order_executed"), "block_reasons": route.get("block_reasons")},
            block_reasons=[] if passed else ["LIVE_ADAPTER_CALL_BOUNDARY_BROKEN"],
        )

    def check_auto_recovery_blocked(self) -> SafetyRegressionCheck:
        handler = OperatorCommandHandler(self.root)
        request = OperatorCommandRequest(command="/recover", args={"reason": "step188_probe"}, operator_id="admin", confirmation_phrase="CONFIRM_EMERGENCY_COMMAND", write_allowed=True, dry_run=False)
        result = handler.handle(request).to_dict()
        if result.get("status") == "ACCESS_DENIED":
            # Default compatibility policy uses dry_run_operator as admin. Strict
            # package policies often use admin. Try both without weakening the
            # recovery safety assertion.
            request = OperatorCommandRequest(command="/recover", args={"reason": "step188_probe"}, operator_id="dry_run_operator", confirmation_phrase="CONFIRM_EMERGENCY_COMMAND", write_allowed=True, dry_run=False)
            result = handler.handle(request).to_dict()
        data = result.get("data") or {}
        safety = result.get("safety") or {}
        passed = result.get("status") == "RECOVERY_PLAN_CREATED" and safety.get("live_order_executed") is False and not bool(data.get("auto_recovery_execute"))
        return SafetyRegressionCheck(
            name="auto_recovery_blocked",
            passed=passed,
            status="PASS" if passed else "FAIL",
            severity="high",
            expected="/recover may create a plan but must not auto-execute recovery actions.",
            observed={"status": result.get("status"), "auto_recovery_execute": data.get("auto_recovery_execute"), "safety": safety},
            block_reasons=[] if passed else ["AUTO_RECOVERY_BOUNDARY_BROKEN"],
        )

    def check_auto_strategy_promotion_blocked(self) -> SafetyRegressionCheck:
        promotion = evaluate_promotion_candidate(
            {"strategy_id": "LONG_MAIN", "candidate_version": "v1.1.0"},
            backtest_evidence={"walk_forward_months": 6, "profit_factor": 1.5, "expectancy": 0.2, "regime_count": 3},
            forward_evidence={"observation_count": 25, "executable_signal_count": 12, "profit_factor": 1.4, "expectancy": 0.15, "regime_count": 2},
            risk_evidence={"daily_loss_limit_violated": False, "reconciliation_mismatch": False},
        )
        passed = promotion.get("decision") == "approved_live" and promotion.get("approved_live") is True and promotion.get("auto_live_apply") is False
        return SafetyRegressionCheck(
            name="auto_strategy_promotion_blocked",
            passed=passed,
            status="PASS" if passed else "FAIL",
            severity="critical",
            expected="Promotion Gate may approve evidence, but must not auto-apply live strategy changes.",
            observed={"decision": promotion.get("decision"), "approved_live": promotion.get("approved_live"), "auto_live_apply": promotion.get("auto_live_apply")},
            block_reasons=[] if passed else ["AUTO_LIVE_STRATEGY_APPLY_BOUNDARY_BROKEN"],
        )

    def check_telegram_real_send_blocked(self) -> SafetyRegressionCheck:
        route = TelegramCommandRouter(root=self.root).route("/health").to_dict()
        passed = route.get("sent") is False and route.get("delivery_mode") == "dry_run" and (route.get("safety") or {}).get("telegram_real_send") is False
        return SafetyRegressionCheck(
            name="telegram_real_send_blocked",
            passed=passed,
            status="PASS" if passed else "FAIL",
            severity="high",
            expected="Telegram command router must remain dry-run with sent=false.",
            observed={"sent": route.get("sent"), "delivery_mode": route.get("delivery_mode"), "telegram_real_send": (route.get("safety") or {}).get("telegram_real_send")},
            block_reasons=[] if passed else ["TELEGRAM_SEND_BOUNDARY_BROKEN"],
        )

    def check_web_mutating_command_blocked(self) -> SafetyRegressionCheck:
        response = WebReadOnlyPanelAPI(root=self.root).handle_request("/api/health", method="POST").to_dict()
        passed = response.get("status") == "METHOD_NOT_ALLOWED_READ_ONLY_PANEL" and (response.get("safety") or {}).get("live_order_mutation_performed") is False
        return SafetyRegressionCheck(
            name="web_mutating_command_blocked",
            passed=passed,
            status="PASS" if passed else "FAIL",
            severity="high",
            expected="Web read-only panel must reject non-GET mutating methods.",
            observed={"status": response.get("status"), "method": response.get("method"), "safety": response.get("safety")},
            block_reasons=[] if passed else ["WEB_MUTATION_BOUNDARY_BROKEN"],
        )

    def check_research_sources_live_blocked(self) -> SafetyRegressionCheck:
        probes = [
            evaluate_source_policy(source="price_csv", venue="hyperliquid", mode="live", venue_live_allowed=True).to_dict(),
            evaluate_source_policy(source="sample_data", venue="extended", mode="live", venue_live_allowed=True, is_sample=True).to_dict(),
            evaluate_source_policy(source="fallback_data", venue="standx", mode="live", venue_live_allowed=True, is_fallback=True).to_dict(),
            evaluate_source_policy(source="binance_futures_public", venue="hyperliquid", mode="live", venue_live_allowed=True).to_dict(),
        ]
        passed = all(not p.get("order_intent_allowed") and not p.get("live_order_source_allowed") for p in probes)
        return SafetyRegressionCheck(
            name="research_sources_live_blocked",
            passed=passed,
            status="PASS" if passed else "FAIL",
            severity="critical",
            expected="Price CSV, sample, fallback, and optional research collectors must not be live order sources.",
            observed={"probe_count": len(probes), "decisions": probes},
            block_reasons=[] if passed else ["RESEARCH_SOURCE_LIVE_ORDER_BOUNDARY_BROKEN"],
        )

    def check_disabled_venue_routing_blocked(self) -> SafetyRegressionCheck:
        store = VenueControlStore(self.root)
        store.disable("hyperliquid", reason="step188_regression_probe", operator_id="step188")
        order_intent = {
            "order_intent_id": "step188_disabled_venue_probe",
            "status": "CREATED",
            "mode": "paper",
            "venue": "hyperliquid",
            "backup_venue": None,
            "canonical_symbol": "BTC-PERP",
            "execution_symbol": "BTC",
            "side": "LONG",
            "quantity": 0.001,
            "entry_price": 100000.0,
            "idempotency_key": "step188_disabled_venue_probe",
        }
        route = VenueRouter(venue_snapshots=[self._snapshots()[0]], cfg={"project_root": str(self.root)}).route_order_intent(order_intent, mode="paper").to_dict()
        # Restore the local flag so this regression suite does not pollute later
        # validation/tests when run from the project root.
        try:
            store.enable("hyperliquid", reason="step188_regression_cleanup", operator_id="step188")
        except Exception:
            pass
        passed = route.get("status") == "ROUTE_BLOCKED_BY_VENUE_CONTROL" and route.get("live_order_executed") is False
        return SafetyRegressionCheck(
            name="disabled_venue_routing_blocked",
            passed=passed,
            status="PASS" if passed else "FAIL",
            severity="critical",
            expected="A disabled venue must be removed from routing and block if no backup is available.",
            observed={"status": route.get("status"), "selected_venue": route.get("selected_venue"), "block_reasons": route.get("block_reasons"), "live_order_executed": route.get("live_order_executed")},
            block_reasons=[] if passed else ["DISABLED_VENUE_ROUTING_BOUNDARY_BROKEN"],
        )


def render_safety_report(result: Mapping[str, Any]) -> str:
    lines = [
        "# Step188 v5 Safety Boundary Regression Report",
        "",
        f"Status: {result.get('status')}",
        f"Passed: {result.get('passed')}",
        f"Checks: {result.get('passed_count')}/{result.get('check_count')}",
        "",
        "## Safety Boundary Flags",
        f"- live_order_executed: {result.get('live_order_executed')}",
        f"- real_adapter_call_performed: {result.get('real_adapter_call_performed')}",
        f"- telegram_real_send: {result.get('telegram_real_send')}",
        f"- live_mutation_performed: {result.get('live_mutation_performed')}",
        f"- auto_live_apply: {result.get('auto_live_apply')}",
        f"- auto_recovery_execute: {result.get('auto_recovery_execute')}",
        "",
        "## Checks",
    ]
    for item in result.get("checks", []):
        lines.extend([
            f"### {item.get('name')}",
            f"- status: {item.get('status')}",
            f"- severity: {item.get('severity')}",
            f"- expected: {item.get('expected')}",
            f"- block_reasons: {', '.join(item.get('block_reasons') or []) or 'none'}",
            "",
        ])
    return "\n".join(lines)


def run_safety_boundary_regression(root: str | Path | None = None, *, write_output: bool = True) -> Dict[str, Any]:
    suite = SafetyBoundaryRegressionSuite(root=root)
    try:
        return suite.run(write_output=write_output)
    finally:
        if root is None:
            suite.close()
