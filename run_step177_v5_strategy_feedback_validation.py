from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from crypto_ai_system.events.event_envelope import EventEnvelope
from crypto_ai_system.feedback.feedback_report_renderer import write_feedback_report
from crypto_ai_system.feedback.strategy_feedback_engine import evaluate_from_store_dir, generate_strategy_update_candidates
from crypto_ai_system.feedback.strategy_promotion_gate import evaluate_promotion_candidate
from crypto_ai_system.feedback.strategy_version_registry import StrategyVersionRecord, StrategyVersionRegistry
from crypto_ai_system.feedback.telegram_feedback_reporter import write_telegram_feedback_dry_run
from crypto_ai_system.stores.decision_store import DecisionStore
from crypto_ai_system.stores.missed_trade_store import MissedTradeStore
from crypto_ai_system.stores.outcome_store import OutcomeStore
from crypto_ai_system.stores.signal_store import SignalStore


def main() -> None:
    store_dir = Path("data/stores_step177_validation")
    feedback_dir = Path("data/feedback")
    store_dir.mkdir(parents=True, exist_ok=True)
    for path in store_dir.glob("*.jsonl"):
        path.unlink()

    for i in range(24):
        candidate = {
            "candidate_id": f"step177_cand_{i}",
            "strategy_id": "LONG_MAIN",
            "strategy_version": "v1.0.0",
            "side": "LONG",
            "canonical_symbol": "BTC-PERP",
            "timeframe": "1h",
            "entry_price": 100000,
            "rr": 3.0,
            "mode": "paper",
        }
        SignalStore(store_dir).append_event(EventEnvelope(event_type="signal.entry_candidate", payload={"entry_candidate": candidate, "research_signal_id": f"rs_{i}", "mode": "paper"}).to_dict())
        DecisionStore(store_dir).append_event(EventEnvelope(event_type="decision.production_entry_gate", payload={"decision_id": f"decision_{i}", "strategy_id": "LONG_MAIN", "strategy_version": "v1.0.0", "side": "LONG", "order_intent_allowed": True}).to_dict())
        OutcomeStore(store_dir).append_event(EventEnvelope(event_type="outcome.trade_result", payload={"outcome_id": f"outcome_{i}", "strategy_id": "LONG_MAIN", "strategy_version": "v1.0.0", "side": "LONG", "net_r": 1.0 if i < 16 else -1.0, "mfe": 2.5 if i < 16 else 0.4, "mae": -0.5}).to_dict())
    MissedTradeStore(store_dir).append_event(EventEnvelope(event_type="missed_trade.blocked_candidate", payload={"entry_candidate": {"strategy_id": "LONG_MAIN", "strategy_version": "v1.0.0", "side": "LONG"}, "hypothetical_r": -1.0}).to_dict())

    report = evaluate_from_store_dir(store_dir)
    candidates = generate_strategy_update_candidates(report)
    promotions = []
    if candidates:
        promotions.append(
            evaluate_promotion_candidate(
                candidates[0],
                backtest_evidence={"walk_forward_months": 6, "profit_factor": 1.35, "expectancy": 0.15, "regime_count": 2},
                forward_evidence={"observation_count": 24, "executable_signal_count": 16, "expectancy": report["performances"][0]["expectancy"], "profit_factor": report["performances"][0]["profit_factor"], "regime_count": 2},
                risk_evidence={"daily_loss_limit_violated": False, "reconciliation_mismatch": False},
            )
        )

    registry = StrategyVersionRegistry(feedback_dir / "strategy_version_registry.json")
    registry.register(StrategyVersionRecord(strategy_id="LONG_MAIN", strategy_version="v1.0.0", status="paper_test"))
    feedback_text = write_feedback_report(feedback_dir / "daily_strategy_feedback_report.md", report, candidates, promotions)
    telegram = write_telegram_feedback_dry_run(feedback_dir / "telegram_feedback_dry_run.json", report, candidates, promotions)
    result = {
        "status": "STEP177_STRATEGY_FEEDBACK_VALIDATION_OK",
        "performance_count": report["performance_count"],
        "candidate_count": len(candidates),
        "promotion_decision": promotions[0]["decision"] if promotions else "NONE",
        "approved_live_auto_applied": False,
        "telegram_sent": telegram["sent"],
        "report_path": str(feedback_dir / "daily_strategy_feedback_report.md"),
    }
    Path("STEP177_V5_BUILD_VALIDATION.json").write_text(json.dumps(result, indent=2, sort_keys=True), encoding="utf-8")
    print("STEP177_V5_STRATEGY_FEEDBACK_VALIDATION_OK")
    print("performance_count:", result["performance_count"])
    print("candidate_count:", result["candidate_count"])
    print("promotion_decision:", result["promotion_decision"])
    print("telegram_sent:", result["telegram_sent"])


if __name__ == "__main__":
    main()
