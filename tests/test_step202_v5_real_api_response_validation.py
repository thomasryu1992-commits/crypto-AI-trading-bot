from __future__ import annotations

import json
import shutil
from pathlib import Path

from crypto_ai_system.data.real_api_response_validator import (
    STEP202_API_VALIDATION_OK,
    STEP202_API_VALIDATION_RESULT_OK,
    build_real_api_response_validation_suite,
    source_specs,
    validate_real_api_response_validation_result,
    validate_source,
)

ROOT = Path(__file__).resolve().parents[1]


def test_step202_real_api_response_suite_validates_captured_samples() -> None:
    result = build_real_api_response_validation_suite(ROOT, write_output=True)
    validation = validate_real_api_response_validation_result(result.json_path)

    assert result.status == STEP202_API_VALIDATION_OK
    assert validation.status == STEP202_API_VALIDATION_RESULT_OK
    assert result.price_data_present is True
    assert result.source_count == len(source_specs())
    assert result.hard_required_failure_count == 0
    assert result.live_cutover_allowed is False
    assert result.external_api_call_performed is False
    assert result.live_order_executed is False
    assert result.real_adapter_call_performed is False
    assert result.telegram_real_send is False


def test_step202_optional_source_missing_defaults_to_neutral(tmp_path: Path) -> None:
    work = tmp_path / "system"
    shutil.copytree(ROOT / "data/price_data", work / "data/price_data")
    sample_dir = work / "data/api_response_samples"
    sample_dir.mkdir(parents=True)
    # Only copy one optional source. Missing optional samples should not become hard failures.
    shutil.copy2(ROOT / "data/api_response_samples/binance_futures_public_sample.json", sample_dir / "binance_futures_public_sample.json")

    result = build_real_api_response_validation_suite(work, write_output=True)
    statuses = {item["source_id"]: item["status"] for item in result.sources}

    assert result.status == STEP202_API_VALIDATION_OK
    assert result.price_data_present is True
    assert statuses["price_csv"] == "PASS"
    assert statuses["defillama_stablecoins"] == "OPTIONAL_MISSING_NEUTRAL"
    assert statuses["coinmetrics_exchange_flow"] == "OPTIONAL_MISSING_NEUTRAL"
    assert result.hard_required_failure_count == 0
    assert result.live_order_executed is False


def test_step202_price_data_is_only_hard_required_source(tmp_path: Path) -> None:
    work = tmp_path / "system"
    (work / "data/api_response_samples").mkdir(parents=True)
    result = build_real_api_response_validation_suite(work, write_output=True)
    price = next(item for item in result.sources if item["source_id"] == "price_csv")

    assert result.status != STEP202_API_VALIDATION_OK
    assert price["status"] == "FAIL"
    assert result.hard_required_failure_count == 1
    assert result.price_data_present is False
    assert result.production_cutover_executable is False
    assert result.live_mode_enable_allowed is False


def test_step202_readiness_fixture_rejects_secret_like_value(tmp_path: Path) -> None:
    work = tmp_path / "system"
    shutil.copytree(ROOT / "data/price_data", work / "data/price_data")
    sample_dir = work / "data/api_response_samples"
    sample_dir.mkdir(parents=True)
    (sample_dir / "standx_readiness_sample.json").write_text(
        json.dumps({"status": "bad", "live_orders_enabled": False, "api_key": "SHOULD_NOT_BE_HERE"}),
        encoding="utf-8",
    )
    spec = next(item for item in source_specs() if item.source_id == "standx_readiness")
    result = validate_source(work, spec)

    assert result.status == "WARN"
    assert any(issue["code"] == "SECRET_LIKE_VALUE_IN_SAMPLE" for issue in result.issues)
    assert result.live_order_source_allowed is False
    assert result.external_api_call_performed is False


def test_step202_result_hash_and_report_outputs_are_valid() -> None:
    result = build_real_api_response_validation_suite(ROOT, write_output=True)
    validation = validate_real_api_response_validation_result(result.json_path)

    assert validation.result_hash_valid is True
    assert validation.markdown_exists is True
    assert validation.no_external_api_call is True
    assert validation.no_live_side_effects is True
    assert validation.has_required_source_coverage is True
    assert validation.blocking_failure_count == 0
