from __future__ import annotations

from pathlib import Path

from crypto_ai_system.events.event_envelope import EventEnvelope
from crypto_ai_system.feedback.feedback_report_renderer import render_feedback_report, write_feedback_report
from crypto_ai_system.feedback.label_generator import generate_labels
from crypto_ai_system.feedback.strategy_feedback_engine import evaluate_from_store_dir, generate_strategy_update_candidates
from crypto_ai_system.feedback.strategy_promotion_gate import evaluate_promotion_candidate
from crypto_ai_system.feedback.strategy_version_registry import STRATEGY_STATUSES, StrategyVersionRecord, StrategyVersionRegistry
from crypto_ai_system.feedback.telegram_feedback_reporter import build_telegram_feedback_message, write_telegram_feedback_dry_run
from crypto_ai_system.stores.decision_store import DecisionStore
from crypto_ai_system.stores.missed_trade_store import MissedTradeStore
from crypto_ai_system.stores.outcome_store import OutcomeStore
from crypto_ai_system.stores.signal_store import SignalStore


def signal_payload(i: int = 0):
    return {
        "entry_candidate": {
            "candidate_id": f"cand177_{i}",
            "strategy_id": "LONG_MAIN",
            "strategy_version": "v1.0.0",
            "side": "LONG",
            "canonical_symbol": "BTC-PERP",
            "timeframe": "1h",
            "entry_price": 100000,
            "stop_loss": 99400,
            "take_profit": 101800,
            "rr": 3.0,
            "mode": "paper",
        },
        "research_signal_id": f"rs177_{i}",
        "mode": "paper",
    }


def test_step177_label_generator_labels_outcomes_and_missed_trades() -> None:
    outcomes = [
        {"strategy_id": "LONG_MAIN", "strategy_version": "v1.0.0", "side": "LONG", "net_r": 3.0, "mfe": 3.4, "mae": -0.3},
    ]
    missed = [
        {"strategy_id": "LONG_MAIN", "strategy_version": "v1.0.0", "side": "LONG", "hypothetical_r": -1.0},
        {"strategy_id": "SHORT_MAIN", "strategy_version": "v1.0.0", "side": "SHORT", "hypothetical_r": 2.0},
    ]
    labels = generate_labels(outcomes, missed)
    assert labels[0]["hit_3r"] is True
    assert labels[1]["loss_avoided"] is True
    assert labels[2]["false_block"] is True


def test_step177_feedback_engine_reads_live_learning_stores(tmp_path: Path) -> None:
    for i in range(25):
        SignalStore(tmp_path).append_event(EventEnvelope(event_type="signal.entry_candidate", payload=signal_payload(i)).to_dict())
        DecisionStore(tmp_path).append_event(EventEnvelope(event_type="decision.production_entry_gate", payload={"decision_id": f"dec{i}", "strategy_id": "LONG_MAIN", "strategy_version": "v1.0.0", "side": "LONG", "order_intent_allowed": True}).to_dict())
        OutcomeStore(tmp_path).append_event(EventEnvelope(event_type="outcome.trade_result", payload={"outcome_id": f"out{i}", "strategy_id": "LONG_MAIN", "strategy_version": "v1.0.0", "side": "LONG", "net_r": 1.0 if i < 17 else -1.0, "mfe": 2.2 if i < 17 else 0.3, "mae": -0.5}).to_dict())
    MissedTradeStore(tmp_path).append_event(EventEnvelope(event_type="missed_trade.blocked_candidate", payload={"entry_candidate": signal_payload(99)["entry_candidate"], "hypothetical_r": -1.0}).to_dict())
    report = evaluate_from_store_dir(tmp_path)
    assert report["status"] == "FEEDBACK_EVALUATED"
    assert report["performance_count"] >= 1
    perf = report["performances"][0]
    assert perf["strategy_id"] == "LONG_MAIN"
    assert perf["expectancy"] > 0
    candidates = generate_strategy_update_candidates(report)
    assert candidates
    assert candidates[0]["auto_live_apply"] is False


def test_step177_strategy_registry_blocks_non_approved_live(tmp_path: Path) -> None:
    registry = StrategyVersionRegistry(tmp_path / "registry.json")
    registry.register(StrategyVersionRecord(strategy_id="LONG_MAIN", strategy_version="v1.0.0", status="paper_test"))
    assert registry.can_create_live_order("LONG_MAIN", "v1.0.0") is False
    registry.register(StrategyVersionRecord(strategy_id="LONG_MAIN", strategy_version="v1.0.1", status="approved_live"))
    assert registry.can_create_live_order("LONG_MAIN", "v1.0.1") is True
    assert "limited_live_test" in STRATEGY_STATUSES


def test_step177_promotion_gate_uses_evidence_not_fixed_autolive() -> None:
    candidate = {"strategy_id": "LONG_MAIN", "candidate_version": "v1.1.0"}
    decision = evaluate_promotion_candidate(
        candidate,
        backtest_evidence={"walk_forward_months": 6, "profit_factor": 1.4, "expectancy": 0.2, "regime_count": 3},
        forward_evidence={"observation_count": 25, "executable_signal_count": 12, "expectancy": 0.25, "profit_factor": 1.35},
        risk_evidence={"daily_loss_limit_violated": False, "reconciliation_mismatch": False},
    )
    assert decision["decision"] == "approved_live"
    assert decision["approved_live"] is True
    assert decision["auto_live_apply"] is False

    rejected = evaluate_promotion_candidate(
        candidate,
        backtest_evidence={"walk_forward_months": 6, "profit_factor": 0.8, "expectancy": -0.1, "regime_count": 3},
        forward_evidence={"observation_count": 25, "executable_signal_count": 12},
        risk_evidence={},
    )
    assert rejected["decision"] == "rejected"


def test_step177_feedback_reports_are_rendered_without_sending(tmp_path: Path) -> None:
    report = {"status": "FEEDBACK_EVALUATED", "performance_count": 1, "label_count": 10, "performances": [{"strategy_id": "LONG_MAIN", "strategy_version": "v1.0.0", "side": "LONG", "observation_count": 25, "executed_count": 20, "blocked_count": 5, "expectancy": 0.3, "profit_factor": 1.5, "max_drawdown_r": -2.0, "candidate_action": "candidate_created"}]}
    candidates = [{"candidate_id": "LONG_MAIN_v1.0.0_candidate", "status": "candidate_created", "auto_live_apply": False}]
    text = render_feedback_report(report, candidates, [])
    assert "Daily Strategy Feedback" in text
    assert "Auto live" in build_telegram_feedback_message(report, candidates, [])
    write_feedback_report(tmp_path / "feedback.md", report, candidates, [])
    dry = write_telegram_feedback_dry_run(tmp_path / "telegram.json", report, candidates, [])
    assert dry["sent"] is False
