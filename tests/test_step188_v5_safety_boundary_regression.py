from pathlib import Path

from crypto_ai_system.safety.safety_boundary_regression import SafetyBoundaryRegressionSuite, run_safety_boundary_regression


def test_step188_safety_boundary_regression_all_checks_pass(tmp_path):
    result = run_safety_boundary_regression(root=tmp_path, write_output=True)
    assert result["passed"] is True
    assert result["status"] == "STEP188_SAFETY_BOUNDARY_REGRESSION_OK"
    assert result["check_count"] == 8
    assert result["failed_count"] == 0
    assert result["live_order_executed"] is False
    assert result["real_adapter_call_performed"] is False
    assert result["telegram_real_send"] is False
    assert result["live_mutation_performed"] is False
    assert result["auto_live_apply"] is False
    assert result["auto_recovery_execute"] is False
    assert (tmp_path / "storage" / "latest" / "step188_safety_boundary_regression_result.json").exists()
    assert (tmp_path / "data" / "reports" / "step188_safety_boundary_regression_report.md").exists()


def test_step188_live_and_source_boundaries_are_critical(tmp_path):
    suite = SafetyBoundaryRegressionSuite(root=tmp_path)
    live = suite.check_live_execution_blocked()
    source = suite.check_research_sources_live_blocked()
    disabled = suite.check_disabled_venue_routing_blocked()
    assert live.passed is True
    assert live.severity == "critical"
    assert source.passed is True
    assert source.severity == "critical"
    assert disabled.passed is True
    assert disabled.severity == "critical"


def test_step188_no_auto_apply_even_when_promotion_is_approved(tmp_path):
    suite = SafetyBoundaryRegressionSuite(root=tmp_path)
    check = suite.check_auto_strategy_promotion_blocked()
    assert check.passed is True
    assert check.observed["decision"] == "approved_live"
    assert check.observed["approved_live"] is True
    assert check.observed["auto_live_apply"] is False
