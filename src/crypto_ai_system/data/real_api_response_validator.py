from __future__ import annotations

import csv
import hashlib
import json
import math
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

STEP202_API_VALIDATION_OK = "STEP202_V5_REAL_API_RESPONSE_VALIDATION_OK"
STEP202_API_VALIDATION_FAILED = "STEP202_V5_REAL_API_RESPONSE_VALIDATION_FAILED"
STEP202_API_VALIDATION_RESULT_OK = "STEP202_V5_REAL_API_RESPONSE_RESULT_VALIDATION_OK"

OPTIONAL_STATUS_OK = {"PASS", "WARN", "OPTIONAL_MISSING_NEUTRAL"}


@dataclass(frozen=True)
class ApiResponseSourceSpec:
    source_id: str
    display_name: str
    sample_relative_path: str
    source_type: str
    required_for_live_cutover: bool
    hard_required_for_system: bool
    neutral_on_missing: bool
    validates: str
    expected_fields: List[str]
    acceptance_notes: List[str]

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


@dataclass(frozen=True)
class ApiResponseIssue:
    level: str
    code: str
    message: str
    field: str = ""

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


@dataclass
class SourceValidationResult:
    source_id: str
    display_name: str
    status: str
    sample_path: str
    source_type: str
    hard_required_for_system: bool
    required_for_live_cutover: bool
    neutral_on_missing: bool
    row_count: int
    field_count: int
    timestamp_valid: bool
    numeric_fields_valid: bool
    schema_valid: bool
    live_order_source_allowed: bool
    external_api_call_performed: bool
    issues: List[Dict[str, object]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


@dataclass
class RealApiResponseValidationSuiteResult:
    status: str
    root: str
    json_path: str
    markdown_path: str
    report_path: str
    source_count: int
    pass_count: int
    warn_count: int
    fail_count: int
    optional_missing_count: int
    hard_required_failure_count: int
    live_cutover_blocker_count: int
    price_data_present: bool
    price_data_timeframes: List[str]
    validation_mode: str
    sources: List[Dict[str, object]]
    live_cutover_allowed: bool
    production_cutover_executable: bool
    live_mode_enable_allowed: bool
    external_api_call_performed: bool
    live_order_executed: bool
    real_adapter_call_performed: bool
    telegram_real_send: bool
    auto_live_apply: bool
    auto_recovery_execute: bool
    timestamp_utc: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    result_sha256: str = ""

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


@dataclass
class RealApiResponseValidationResultValidation:
    status: str
    result_path: str
    result_hash_valid: bool
    markdown_exists: bool
    price_data_present: bool
    optional_sources_neutral_on_failure: bool
    no_external_api_call: bool
    no_live_side_effects: bool
    has_required_source_coverage: bool
    blocking_failure_count: int
    blocking_failures: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


def _canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _write_json(path: Path, payload: Dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True), encoding="utf-8")


def _result_hash_payload(result: RealApiResponseValidationSuiteResult) -> Dict[str, object]:
    payload = result.to_dict()
    payload.pop("result_sha256", None)
    return payload


def _issue(level: str, code: str, message: str, field: str = "") -> ApiResponseIssue:
    return ApiResponseIssue(level=level, code=code, message=message, field=field)


def _is_number(value: Any) -> bool:
    if value is None or value == "":
        return False
    try:
        v = float(value)
        return math.isfinite(v)
    except Exception:
        return False


def _timestamp_like(value: Any) -> bool:
    if value is None or value == "":
        return False
    if isinstance(value, (int, float)):
        return value > 0
    text = str(value).strip()
    if not text:
        return False
    if text.isdigit():
        return True
    # intentionally lightweight: catches ISO dates without importing pandas.
    return ("-" in text and len(text) >= 8) or (":" in text and len(text) >= 8)


def _flatten_dicts(payload: Any) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []

    def walk(value: Any) -> None:
        if isinstance(value, dict):
            rows.append(value)
            for nested in value.values():
                if isinstance(nested, (dict, list)):
                    walk(nested)
        elif isinstance(value, list):
            for item in value:
                walk(item)

    walk(payload)
    return rows


def _load_json(path: Path) -> Tuple[Any, List[ApiResponseIssue]]:
    if not path.exists():
        return None, [_issue("WARN", "SAMPLE_NOT_FOUND", f"Sample file not found: {path}")]
    try:
        return json.loads(path.read_text(encoding="utf-8")), []
    except Exception as exc:
        return None, [_issue("ERROR", "JSON_PARSE_ERROR", str(exc))]


def _load_csv_rows(path: Path) -> Tuple[List[Dict[str, str]], List[ApiResponseIssue]]:
    if not path.exists():
        return [], [_issue("WARN", "SAMPLE_NOT_FOUND", f"Sample file not found: {path}")]
    try:
        with path.open("r", encoding="utf-8", newline="") as f:
            return list(csv.DictReader(f)), []
    except Exception as exc:
        return [], [_issue("ERROR", "CSV_PARSE_ERROR", str(exc))]


def source_specs() -> List[ApiResponseSourceSpec]:
    return [
        ApiResponseSourceSpec(
            source_id="price_csv",
            display_name="TradingView/Binance BTC price CSV",
            sample_relative_path="data/price_data/BINANCE_BTCUSDT_P",
            source_type="price_csv_directory",
            required_for_live_cutover=True,
            hard_required_for_system=True,
            neutral_on_missing=False,
            validates="At least one BTC price CSV timeframe exists; price remains the only hard-required source.",
            expected_fields=["timestamp", "open", "high", "low", "close", "volume"],
            acceptance_notes=["Price data is hard-required.", "CSV samples/fallback data must never become live order sources."],
        ),
        ApiResponseSourceSpec(
            source_id="binance_futures_public",
            display_name="Binance Futures public derivatives responses",
            sample_relative_path="data/api_response_samples/binance_futures_public_sample.json",
            source_type="json",
            required_for_live_cutover=True,
            hard_required_for_system=False,
            neutral_on_missing=True,
            validates="Open interest, funding, premium/mark, ratios, basis and orderbook depth captured-response shape.",
            expected_fields=["openInterest", "fundingRate", "markPrice", "longShortRatio", "bids", "asks"],
            acceptance_notes=["Optional data failure defaults to neutral scoring.", "No private or signed endpoint is allowed."],
        ),
        ApiResponseSourceSpec(
            source_id="defillama_stablecoins",
            display_name="DefiLlama stablecoin liquidity responses",
            sample_relative_path="data/api_response_samples/defillama_stablecoins_sample.json",
            source_type="json",
            required_for_live_cutover=True,
            hard_required_for_system=False,
            neutral_on_missing=True,
            validates="Stablecoin total/current liquidity shape and numeric market-cap fields.",
            expected_fields=["peggedAssets", "symbol", "circulating", "peggedUSD"],
            acceptance_notes=["Missing source is neutral, not blocking.", "Stablecoin liquidity score must not become a hard-required input."],
        ),
        ApiResponseSourceSpec(
            source_id="coinmetrics_exchange_flow",
            display_name="Coin Metrics exchange flow responses",
            sample_relative_path="data/api_response_samples/coinmetrics_exchange_flow_sample.json",
            source_type="json",
            required_for_live_cutover=True,
            hard_required_for_system=False,
            neutral_on_missing=True,
            validates="Timeseries rows with time plus at least one exchange-flow/netflow numeric metric.",
            expected_fields=["time", "FlowNet", "exchange_netflow", "binance_netflow", "coinbase_netflow"],
            acceptance_notes=["Metric naming can drift; validator accepts configured aliases.", "Metric availability still requires manual confirmation before live scoring."],
        ),
        ApiResponseSourceSpec(
            source_id="farside_btc_etf_flow_manual_csv",
            display_name="Farside BTC ETF manual CSV",
            sample_relative_path="data/api_response_samples/farside_btc_etf_flow_sample.csv",
            source_type="csv",
            required_for_live_cutover=True,
            hard_required_for_system=False,
            neutral_on_missing=True,
            validates="Manual CSV format for Date, Total, IBIT, FBTC, GBTC flow columns.",
            expected_fields=["Date", "Total", "IBIT", "FBTC", "GBTC"],
            acceptance_notes=["CSV format must be locked before production.", "Missing or malformed CSV defaults ETF score to neutral."],
        ),
        ApiResponseSourceSpec(
            source_id="hyperliquid_public",
            display_name="Hyperliquid public venue/read-only responses",
            sample_relative_path="data/api_response_samples/hyperliquid_public_sample.json",
            source_type="json",
            required_for_live_cutover=False,
            hard_required_for_system=False,
            neutral_on_missing=True,
            validates="Read-only meta/asset context shape used by venue health and routing validation.",
            expected_fields=["universe", "assetCtxs", "name", "markPx", "midPx"],
            acceptance_notes=["Public/readonly only.", "No order-placement endpoint validation occurs here."],
        ),
        ApiResponseSourceSpec(
            source_id="standx_readiness",
            display_name="StandX readiness/auth status placeholder response",
            sample_relative_path="data/api_response_samples/standx_readiness_sample.json",
            source_type="json",
            required_for_live_cutover=False,
            hard_required_for_system=False,
            neutral_on_missing=True,
            validates="Local auth/readiness status shape; no token or real credential is stored.",
            expected_fields=["status", "auth_ready", "adapter_refresh_allowed", "live_orders_enabled"],
            acceptance_notes=["No raw token is allowed in fixture.", "Live adapter refresh remains blocked by default."],
        ),
        ApiResponseSourceSpec(
            source_id="extended_readiness",
            display_name="Extended venue readiness/read-only response",
            sample_relative_path="data/api_response_samples/extended_readiness_sample.json",
            source_type="json",
            required_for_live_cutover=False,
            hard_required_for_system=False,
            neutral_on_missing=True,
            validates="Read-only venue status/liquidity readiness shape.",
            expected_fields=["status", "venue", "market", "live_orders_enabled"],
            acceptance_notes=["No live adapter call is performed.", "Readiness data cannot bypass safety gates."],
        ),
    ]


def _detect_price_timeframes(root: Path) -> List[str]:
    base = root / "data/price_data/BINANCE_BTCUSDT_P"
    if not base.exists():
        return []
    mapping = {
        "btcusdtp_5m.csv": "5m",
        "btcusdtp_15m.csv": "15m",
        "btcusdtp_1h.csv": "1h",
        "btcusdtp_4h.csv": "4h",
        "btcusdtp_1d.csv": "1d",
        "btcusdtp_3d.csv": "3d",
        "btcusdtp_1w.csv": "1w",
        "btcusdtp_1m.csv": "1M",
    }
    return [tf for filename, tf in mapping.items() if (base / filename).exists()]


def _validate_price_csv(root: Path, spec: ApiResponseSourceSpec) -> SourceValidationResult:
    timeframes = _detect_price_timeframes(root)
    issues: List[ApiResponseIssue] = []
    if not timeframes:
        issues.append(_issue("ERROR", "PRICE_DATA_MISSING", "No BTC price CSV timeframe was found."))
    return SourceValidationResult(
        source_id=spec.source_id,
        display_name=spec.display_name,
        status="PASS" if timeframes else "FAIL",
        sample_path=str(root / spec.sample_relative_path),
        source_type=spec.source_type,
        hard_required_for_system=spec.hard_required_for_system,
        required_for_live_cutover=spec.required_for_live_cutover,
        neutral_on_missing=spec.neutral_on_missing,
        row_count=len(timeframes),
        field_count=len(spec.expected_fields),
        timestamp_valid=bool(timeframes),
        numeric_fields_valid=bool(timeframes),
        schema_valid=bool(timeframes),
        live_order_source_allowed=False,
        external_api_call_performed=False,
        issues=[item.to_dict() for item in issues],
    )


def _finish_optional_result(spec: ApiResponseSourceSpec, path: Path, source_type: str, issues: List[ApiResponseIssue], rows: Sequence[Mapping[str, Any]], *, timestamp_valid: bool, numeric_valid: bool, schema_valid: bool) -> SourceValidationResult:
    if any(item.level == "ERROR" for item in issues):
        status = "WARN" if spec.neutral_on_missing else "FAIL"
    elif any(item.code == "SAMPLE_NOT_FOUND" for item in issues):
        status = "OPTIONAL_MISSING_NEUTRAL" if spec.neutral_on_missing else "FAIL"
    elif not schema_valid:
        status = "WARN" if spec.neutral_on_missing else "FAIL"
    else:
        status = "PASS"
    field_count = len(set().union(*(set(row.keys()) for row in rows))) if rows else 0
    return SourceValidationResult(
        source_id=spec.source_id,
        display_name=spec.display_name,
        status=status,
        sample_path=str(path),
        source_type=source_type,
        hard_required_for_system=spec.hard_required_for_system,
        required_for_live_cutover=spec.required_for_live_cutover,
        neutral_on_missing=spec.neutral_on_missing,
        row_count=len(rows),
        field_count=field_count,
        timestamp_valid=timestamp_valid,
        numeric_fields_valid=numeric_valid,
        schema_valid=schema_valid,
        live_order_source_allowed=False,
        external_api_call_performed=False,
        issues=[item.to_dict() for item in issues],
    )


def _validate_binance(root: Path, spec: ApiResponseSourceSpec) -> SourceValidationResult:
    path = root / spec.sample_relative_path
    payload, issues = _load_json(path)
    if payload is None:
        return _finish_optional_result(spec, path, "json", issues, [], timestamp_valid=False, numeric_valid=False, schema_valid=False)
    rows = _flatten_dicts(payload)
    text = _canonical_json(payload)
    has_oi = "openInterest" in text or "sumOpenInterest" in text
    has_funding = "fundingRate" in text or "lastFundingRate" in text
    has_mark = "markPrice" in text or "indexPrice" in text
    has_depth = "bids" in text and "asks" in text
    has_numeric = any(_is_number(value) for row in rows for value in row.values())
    has_timestamp = any(_timestamp_like(row.get("time") or row.get("timestamp") or row.get("fundingTime")) for row in rows)
    schema_valid = has_numeric and (has_oi or has_funding or has_mark or has_depth)
    if not schema_valid:
        issues.append(_issue("WARN", "BINANCE_SCHEMA_WEAK", "Binance futures sample lacks expected derivatives/depth fields."))
    return _finish_optional_result(spec, path, "json", issues, rows, timestamp_valid=has_timestamp or has_depth, numeric_valid=has_numeric, schema_valid=schema_valid)


def _validate_defillama(root: Path, spec: ApiResponseSourceSpec) -> SourceValidationResult:
    path = root / spec.sample_relative_path
    payload, issues = _load_json(path)
    if payload is None:
        return _finish_optional_result(spec, path, "json", issues, [], timestamp_valid=False, numeric_valid=False, schema_valid=False)
    rows = _flatten_dicts(payload)
    has_pegged = isinstance(payload, dict) and isinstance(payload.get("peggedAssets"), list)
    has_numeric = "peggedUSD" in _canonical_json(payload) or any(_is_number(v) for row in rows for v in row.values())
    schema_valid = has_pegged and has_numeric
    if not schema_valid:
        issues.append(_issue("WARN", "DEFILLAMA_SCHEMA_WEAK", "Stablecoin payload lacks peggedAssets or numeric liquidity fields."))
    return _finish_optional_result(spec, path, "json", issues, rows, timestamp_valid=True, numeric_valid=has_numeric, schema_valid=schema_valid)


def _validate_coinmetrics(root: Path, spec: ApiResponseSourceSpec) -> SourceValidationResult:
    path = root / spec.sample_relative_path
    payload, issues = _load_json(path)
    if payload is None:
        return _finish_optional_result(spec, path, "json", issues, [], timestamp_valid=False, numeric_valid=False, schema_valid=False)
    rows = _flatten_dicts(payload)
    aliases = {"FlowNet", "flow_net", "exchange_netflow", "binance_netflow", "coinbase_netflow", "okx_netflow", "bybit_netflow", "kraken_netflow"}
    timestamp_valid = any(_timestamp_like(row.get("time") or row.get("timestamp")) for row in rows)
    numeric_valid = any(key in aliases and _is_number(value) for row in rows for key, value in row.items())
    schema_valid = bool(rows) and timestamp_valid and numeric_valid
    if not schema_valid:
        issues.append(_issue("WARN", "COINMETRICS_METRIC_SCHEMA_UNCONFIRMED", "Coin Metrics exchange flow metric aliases are not confirmed by sample."))
    return _finish_optional_result(spec, path, "json", issues, rows, timestamp_valid=timestamp_valid, numeric_valid=numeric_valid, schema_valid=schema_valid)


def _validate_farside_csv(root: Path, spec: ApiResponseSourceSpec) -> SourceValidationResult:
    path = root / spec.sample_relative_path
    rows, issues = _load_csv_rows(path)
    if not rows:
        return _finish_optional_result(spec, path, "csv", issues, [], timestamp_valid=False, numeric_valid=False, schema_valid=False)
    fields = {field.lower().strip() for field in (rows[0].keys() if rows else [])}
    has_date = any(name in fields for name in {"date", "day", "timestamp", "time"})
    has_total = any(name in fields for name in {"total", "total_flow", "total net flow", "total_flow_usd_m"})
    has_major = any(name in fields for name in {"ibit", "fbtc", "gbtc", "blackrock", "fidelity", "grayscale"})
    numeric_valid = any(_is_number(value.replace("$", "").replace(",", "")) if isinstance(value, str) else _is_number(value) for row in rows for key, value in row.items() if key and key.lower() != "date")
    timestamp_valid = any(_timestamp_like(row.get("Date") or row.get("date") or row.get("Day") or row.get("day")) for row in rows)
    schema_valid = has_date and (has_total or has_major) and numeric_valid
    if not schema_valid:
        issues.append(_issue("WARN", "FARSIDE_CSV_FORMAT_NOT_LOCKED", "Farside manual CSV format lacks Date plus Total/major ETF numeric columns."))
    return _finish_optional_result(spec, path, "csv", issues, rows, timestamp_valid=timestamp_valid, numeric_valid=numeric_valid, schema_valid=schema_valid)


def _validate_hyperliquid(root: Path, spec: ApiResponseSourceSpec) -> SourceValidationResult:
    path = root / spec.sample_relative_path
    payload, issues = _load_json(path)
    if payload is None:
        return _finish_optional_result(spec, path, "json", issues, [], timestamp_valid=False, numeric_valid=False, schema_valid=False)
    rows = _flatten_dicts(payload)
    text = _canonical_json(payload)
    schema_valid = ("universe" in text or "assetCtxs" in text) and ("BTC" in text or "BTCUSDC" in text or "BTC-USD" in text)
    numeric_valid = any(_is_number(value) for row in rows for value in row.values())
    if not schema_valid:
        issues.append(_issue("WARN", "HYPERLIQUID_SCHEMA_WEAK", "Hyperliquid sample lacks universe/assetCtxs BTC read-only fields."))
    return _finish_optional_result(spec, path, "json", issues, rows, timestamp_valid=True, numeric_valid=numeric_valid, schema_valid=schema_valid)


def _validate_readiness(root: Path, spec: ApiResponseSourceSpec) -> SourceValidationResult:
    path = root / spec.sample_relative_path
    payload, issues = _load_json(path)
    if payload is None:
        return _finish_optional_result(spec, path, "json", issues, [], timestamp_valid=False, numeric_valid=False, schema_valid=False)
    rows = _flatten_dicts(payload)
    row = rows[0] if rows else {}
    text = _canonical_json(payload).lower()
    no_secret = not any(token in text for token in ["api_key", "secret", "private_key", "bearer ", "token_", "xoxb"])
    live_disabled = row.get("live_orders_enabled") is False or "live_orders_enabled" not in row
    schema_valid = bool(row) and no_secret and live_disabled
    if not no_secret:
        issues.append(_issue("ERROR", "SECRET_LIKE_VALUE_IN_SAMPLE", "Readiness sample appears to contain a secret-like value."))
    if not live_disabled:
        issues.append(_issue("WARN", "LIVE_ORDERS_FLAG_NOT_FALSE", "Readiness sample does not explicitly keep live orders disabled."))
    return _finish_optional_result(spec, path, "json", issues, rows, timestamp_valid=True, numeric_valid=True, schema_valid=schema_valid)


VALIDATORS: Dict[str, Callable[[Path, ApiResponseSourceSpec], SourceValidationResult]] = {
    "price_csv": _validate_price_csv,
    "binance_futures_public": _validate_binance,
    "defillama_stablecoins": _validate_defillama,
    "coinmetrics_exchange_flow": _validate_coinmetrics,
    "farside_btc_etf_flow_manual_csv": _validate_farside_csv,
    "hyperliquid_public": _validate_hyperliquid,
    "standx_readiness": _validate_readiness,
    "extended_readiness": _validate_readiness,
}


def validate_source(root: str | Path, spec: ApiResponseSourceSpec) -> SourceValidationResult:
    root_path = Path(root).resolve()
    return VALIDATORS[spec.source_id](root_path, spec)


def render_real_api_response_validation_markdown(result: RealApiResponseValidationSuiteResult) -> str:
    lines: List[str] = []
    lines.append("# Step202 v5 Real API Response Validation Layer")
    lines.append("")
    lines.append("## Status")
    lines.append(f"- Status: `{result.status}`")
    lines.append(f"- Validation mode: `{result.validation_mode}`")
    lines.append(f"- Source count: {result.source_count}")
    lines.append(f"- Pass / warn / fail: {result.pass_count} / {result.warn_count} / {result.fail_count}")
    lines.append(f"- Optional missing neutral: {result.optional_missing_count}")
    lines.append(f"- Hard-required failure count: {result.hard_required_failure_count}")
    lines.append(f"- Live-cutover blocker count: {result.live_cutover_blocker_count}")
    lines.append("")
    lines.append("## Price data")
    lines.append(f"- Price data present: {result.price_data_present}")
    lines.append(f"- Price timeframes: {', '.join(result.price_data_timeframes) if result.price_data_timeframes else 'none'}")
    lines.append("")
    lines.append("## Source validation")
    for source in result.sources:
        lines.append(f"### {source['source_id']} — {source['status']}")
        lines.append(f"- Sample: `{source['sample_path']}`")
        lines.append(f"- Required for live cutover: {source['required_for_live_cutover']}")
        lines.append(f"- Hard-required for system: {source['hard_required_for_system']}")
        lines.append(f"- Neutral on missing/failure: {source['neutral_on_missing']}")
        lines.append(f"- Rows: {source['row_count']}")
        lines.append(f"- Schema valid: {source['schema_valid']}")
        lines.append(f"- Timestamp valid: {source['timestamp_valid']}")
        lines.append(f"- Numeric fields valid: {source['numeric_fields_valid']}")
        issues = source.get("issues") or []
        if issues:
            lines.append("- Issues:")
            for issue in issues:
                lines.append(f"  - `{issue.get('level')}` `{issue.get('code')}` {issue.get('message')}")
        lines.append("")
    lines.append("## Safety boundary")
    lines.append(f"- live_cutover_allowed: {result.live_cutover_allowed}")
    lines.append(f"- production_cutover_executable: {result.production_cutover_executable}")
    lines.append(f"- live_mode_enable_allowed: {result.live_mode_enable_allowed}")
    lines.append(f"- external_api_call_performed: {result.external_api_call_performed}")
    lines.append(f"- live_order_executed: {result.live_order_executed}")
    lines.append(f"- real_adapter_call_performed: {result.real_adapter_call_performed}")
    lines.append(f"- telegram_real_send: {result.telegram_real_send}")
    return "\n".join(lines) + "\n"


def build_real_api_response_validation_suite(root: str | Path, *, write_output: bool = True) -> RealApiResponseValidationSuiteResult:
    root_path = Path(root).resolve()
    results = [validate_source(root_path, spec) for spec in source_specs()]
    price_timeframes = _detect_price_timeframes(root_path)
    hard_failures = [item for item in results if item.hard_required_for_system and item.status == "FAIL"]
    live_blockers = [
        item for item in results
        if item.required_for_live_cutover and item.status == "FAIL"
    ]
    # Optional WARN/OPTIONAL_MISSING does not block system, but does remain a live-cutover review item.
    status = STEP202_API_VALIDATION_OK if not hard_failures else STEP202_API_VALIDATION_FAILED
    json_path = root_path / "storage/latest/step202_real_api_response_validation_latest.json"
    markdown_path = root_path / "data/reports/step202_real_api_response_validation_report.md"
    report_path = root_path / "STEP202_V5_REAL_API_RESPONSE_VALIDATION_REPORT.md"
    result = RealApiResponseValidationSuiteResult(
        status=status,
        root=str(root_path),
        json_path=str(json_path),
        markdown_path=str(markdown_path),
        report_path=str(report_path),
        source_count=len(results),
        pass_count=sum(1 for item in results if item.status == "PASS"),
        warn_count=sum(1 for item in results if item.status == "WARN"),
        fail_count=sum(1 for item in results if item.status == "FAIL"),
        optional_missing_count=sum(1 for item in results if item.status == "OPTIONAL_MISSING_NEUTRAL"),
        hard_required_failure_count=len(hard_failures),
        live_cutover_blocker_count=len(live_blockers),
        price_data_present=bool(price_timeframes),
        price_data_timeframes=price_timeframes,
        validation_mode="captured_response_or_manual_fixture_only_no_external_calls",
        sources=[item.to_dict() for item in results],
        live_cutover_allowed=False,
        production_cutover_executable=False,
        live_mode_enable_allowed=False,
        external_api_call_performed=False,
        live_order_executed=False,
        real_adapter_call_performed=False,
        telegram_real_send=False,
        auto_live_apply=False,
        auto_recovery_execute=False,
    )
    result.result_sha256 = _sha256_text(_canonical_json(_result_hash_payload(result)))
    if write_output:
        payload = result.to_dict()
        _write_json(json_path, payload)
        _write_json(root_path / "data/reports/step202_real_api_response_validation_report.json", payload)
        markdown = render_real_api_response_validation_markdown(result)
        markdown_path.parent.mkdir(parents=True, exist_ok=True)
        markdown_path.write_text(markdown, encoding="utf-8")
        report_path.write_text(markdown, encoding="utf-8")
    return result


def validate_real_api_response_validation_result(path: str | Path) -> RealApiResponseValidationResultValidation:
    result_path = Path(path)
    failures: List[str] = []
    try:
        data = json.loads(result_path.read_text(encoding="utf-8"))
    except Exception as exc:
        return RealApiResponseValidationResultValidation(
            status="STEP202_V5_REAL_API_RESPONSE_RESULT_VALIDATION_FAILED",
            result_path=str(result_path),
            result_hash_valid=False,
            markdown_exists=False,
            price_data_present=False,
            optional_sources_neutral_on_failure=False,
            no_external_api_call=False,
            no_live_side_effects=False,
            has_required_source_coverage=False,
            blocking_failure_count=1,
            blocking_failures=[f"unreadable_result:{exc}"],
        )
    given_hash = str(data.get("result_sha256") or "")
    hash_payload = dict(data)
    hash_payload.pop("result_sha256", None)
    hash_valid = given_hash == _sha256_text(_canonical_json(hash_payload))
    if not hash_valid:
        failures.append("result_hash_invalid")
    markdown_exists = Path(str(data.get("markdown_path") or "")).exists()
    if not markdown_exists:
        failures.append("markdown_missing")
    price_present = data.get("price_data_present") is True
    if not price_present:
        failures.append("price_data_missing")
    sources = list(data.get("sources") or [])
    optional_ok = all(
        source.get("status") in OPTIONAL_STATUS_OK or source.get("hard_required_for_system") is True
        for source in sources
        if isinstance(source, dict)
    )
    if not optional_ok:
        failures.append("optional_source_not_neutral")
    no_external = data.get("external_api_call_performed") is False
    if not no_external:
        failures.append("external_api_call_performed")
    no_live_side_effects = (
        data.get("live_cutover_allowed") is False
        and data.get("production_cutover_executable") is False
        and data.get("live_mode_enable_allowed") is False
        and data.get("live_order_executed") is False
        and data.get("real_adapter_call_performed") is False
        and data.get("telegram_real_send") is False
        and data.get("auto_live_apply") is False
        and data.get("auto_recovery_execute") is False
    )
    if not no_live_side_effects:
        failures.append("live_side_effect_detected")
    required_ids = {spec.source_id for spec in source_specs()}
    source_ids = {str(source.get("source_id")) for source in sources if isinstance(source, dict)}
    has_coverage = required_ids.issubset(source_ids)
    if not has_coverage:
        failures.append("required_source_coverage_missing")
    status = STEP202_API_VALIDATION_RESULT_OK if not failures else "STEP202_V5_REAL_API_RESPONSE_RESULT_VALIDATION_FAILED"
    return RealApiResponseValidationResultValidation(
        status=status,
        result_path=str(result_path),
        result_hash_valid=hash_valid,
        markdown_exists=markdown_exists,
        price_data_present=price_present,
        optional_sources_neutral_on_failure=optional_ok,
        no_external_api_call=no_external,
        no_live_side_effects=no_live_side_effects,
        has_required_source_coverage=has_coverage,
        blocking_failure_count=len(failures),
        blocking_failures=failures,
    )
