from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import pandas as pd

from crypto_ai_system.backtest.strategy_validation_plan import (
    DEFAULT_PERMISSION_MODES,
    DEFAULT_RR_VALUES,
    DEFAULT_SIDES,
    DEFAULT_TIMEFRAMES,
    build_strategy_validation_experiments,
)

STEP203_STATUS_OK = "STEP203_V5_STRATEGY_BACKTEST_MATRIX_EXECUTION_OK"
STEP203_VALIDATION_OK = "STEP203_V5_STRATEGY_BACKTEST_MATRIX_VALIDATION_OK"

PRICE_FILE_BY_TIMEFRAME = {
    "15m": "data/price_data/BINANCE_BTCUSDT_P/btcusdtp_15m.csv",
    "1h": "data/price_data/BINANCE_BTCUSDT_P/btcusdtp_1h.csv",
    "4h": "data/price_data/BINANCE_BTCUSDT_P/btcusdtp_4h.csv",
}

MAX_HOLD_BARS = {"15m": 96, "1h": 48, "4h": 30}
MIN_TRADE_COUNT_BY_TIMEFRAME = {"15m": 20, "1h": 12, "4h": 8}
_PRICE_FRAME_CACHE: Dict[str, pd.DataFrame] = {}


@dataclass
class StrategyExperimentMetrics:
    experiment_id: str
    comparison_group: str
    timeframe: str
    rr: float
    side: str
    permission_mode: str
    total_trades: int
    win_rate: float
    expectancy_r: float
    profit_factor: float
    max_drawdown_pct: float
    average_r: float
    mfe_r: float
    mae_r: float
    trade_frequency_per_day: float
    by_side: Dict[str, Any]
    by_market_regime: Dict[str, Any]
    status: str
    status_reason: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class StrategyComparisonResult:
    comparison_group: str
    timeframe: str
    rr: float
    side: str
    price_structure_expectancy_r: float
    permission_gate_expectancy_r: float
    expectancy_delta_r: float
    price_structure_max_drawdown_pct: float
    permission_gate_max_drawdown_pct: float
    drawdown_delta_pct: float
    price_structure_total_trades: int
    permission_gate_total_trades: int
    permission_gate_trade_retention: float
    preferred_mode: str
    conclusion: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class Step203StrategyMatrixExecutionResult:
    status: str
    root: str
    experiment_count: int
    comparison_group_count: int
    metrics_csv_path: str
    metrics_json_path: str
    comparison_json_path: str
    markdown_report_path: str
    timeframes: List[str]
    rr_values: List[float]
    permission_modes: List[str]
    sides: List[str]
    executed_backtest_count: int
    skipped_backtest_count: int
    valid_comparison_count: int
    top_candidates: List[Dict[str, Any]]
    risk_notes: List[str]
    backtest_execution_performed: bool
    external_api_call_performed: bool
    live_order_executed: bool
    real_adapter_call_performed: bool
    telegram_real_send: bool
    production_cutover_executable: bool
    live_mode_enable_allowed: bool
    timestamp_utc: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    result_sha256: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class Step203ValidationResult:
    status: str
    result_path: str
    result_hash_valid: bool
    metrics_csv_exists: bool
    metrics_json_exists: bool
    comparison_json_exists: bool
    markdown_report_exists: bool
    has_48_experiments: bool
    has_24_comparison_groups: bool
    has_permission_gate_comparison: bool
    has_long_and_short: bool
    backtest_execution_performed: bool
    no_external_api_calls: bool
    no_live_side_effects: bool
    blocking_failure_count: int
    blocking_failures: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True), encoding="utf-8")


def _result_hash_payload(result: Step203StrategyMatrixExecutionResult) -> Dict[str, Any]:
    payload = result.to_dict()
    payload.pop("result_sha256", None)
    return payload


def _load_price_frame(root: Path, timeframe: str) -> pd.DataFrame:
    cache_key = f"{root}:{timeframe}"
    if cache_key in _PRICE_FRAME_CACHE:
        return _PRICE_FRAME_CACHE[cache_key].copy()
    path = root / PRICE_FILE_BY_TIMEFRAME[timeframe]
    if not path.exists():
        raise FileNotFoundError(f"missing price file for {timeframe}: {path}")
    df = pd.read_csv(path)
    required = {"time", "open", "high", "low", "close"}
    missing = sorted(required - set(df.columns))
    if missing:
        raise ValueError(f"price file {path} missing columns: {missing}")
    out = df.copy()
    out["timestamp"] = pd.to_datetime(out["time"], unit="s", errors="coerce", utc=True)
    for col in ["open", "high", "low", "close"]:
        out[col] = pd.to_numeric(out[col], errors="coerce")
    out["rsi"] = pd.to_numeric(out.get("RSI", 50), errors="coerce").fillna(50)
    ema_candidates = [col for col in out.columns if str(col).startswith("EMA")]
    if ema_candidates:
        out["ema_fast"] = pd.to_numeric(out[ema_candidates[0]], errors="coerce").fillna(out["close"])
        out["ema_slow"] = pd.to_numeric(out[ema_candidates[-1]], errors="coerce").fillna(out["close"])
    else:
        out["ema_fast"] = out["close"].ewm(span=12, adjust=False).mean()
        out["ema_slow"] = out["close"].ewm(span=48, adjust=False).mean()
    out["cvd"] = pd.to_numeric(out.get("CVD", 0), errors="coerce").ffill().fillna(0)
    out["cvd_delta"] = out["cvd"].diff().fillna(0)
    high_low = out["high"] - out["low"]
    high_close = (out["high"] - out["close"].shift()).abs()
    low_close = (out["low"] - out["close"].shift()).abs()
    tr = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
    out["atr"] = tr.rolling(14, min_periods=5).mean().fillna(tr.expanding().mean()).fillna(out["close"] * 0.005)
    out["market_regime"] = "RANGE"
    out.loc[(out["close"] > out["ema_slow"]) & (out["ema_fast"] > out["ema_slow"]), "market_regime"] = "TREND_UP"
    out.loc[(out["close"] < out["ema_slow"]) & (out["ema_fast"] < out["ema_slow"]), "market_regime"] = "TREND_DOWN"
    cached = out.dropna(subset=["timestamp", "open", "high", "low", "close", "atr"]).reset_index(drop=True)
    _PRICE_FRAME_CACHE[cache_key] = cached
    return cached.copy()


def _price_structure_signal(row: pd.Series, side: str) -> bool:
    if side == "LONG":
        return bool((row["close"] > row["ema_slow"] and row["rsi"] >= 48) or (row["rsi"] >= 55 and row["cvd_delta"] > 0))
    return bool((row["close"] < row["ema_slow"] and row["rsi"] <= 52) or (row["rsi"] <= 45 and row["cvd_delta"] < 0))


def _permission_gate_allows(row: pd.Series, side: str) -> bool:
    if side == "LONG":
        return bool(row["close"] > row["ema_slow"] and row["rsi"] >= 53 and row["cvd_delta"] >= 0)
    return bool(row["close"] < row["ema_slow"] and row["rsi"] <= 47 and row["cvd_delta"] <= 0)


def _simulate_trade(df: pd.DataFrame, entry_idx: int, side: str, rr: float, max_hold_bars: int) -> Optional[Dict[str, Any]]:
    signal_row = df.iloc[entry_idx]
    next_idx = entry_idx + 1
    if next_idx >= len(df):
        return None
    entry_row = df.iloc[next_idx]
    entry = float(entry_row["open"])
    atr = max(float(signal_row["atr"]), entry * 0.001)
    if side == "LONG":
        stop = entry - atr
        target = entry + rr * atr
    else:
        stop = entry + atr
        target = entry - rr * atr
    best_r = 0.0
    worst_r = 0.0
    exit_r = 0.0
    exit_ts = df.iloc[min(next_idx + max_hold_bars, len(df) - 1)]["timestamp"]
    exit_reason = "TIME_EXIT"
    for j in range(next_idx, min(len(df), next_idx + max_hold_bars + 1)):
        row = df.iloc[j]
        high = float(row["high"])
        low = float(row["low"])
        if side == "LONG":
            best_r = max(best_r, (high - entry) / atr)
            worst_r = min(worst_r, (low - entry) / atr)
            hit_stop = low <= stop
            hit_target = high >= target
        else:
            best_r = max(best_r, (entry - low) / atr)
            worst_r = min(worst_r, (entry - high) / atr)
            hit_stop = high >= stop
            hit_target = low <= target
        if hit_stop and hit_target:
            exit_r = -1.0
            exit_ts = row["timestamp"]
            exit_reason = "STOP_AND_TARGET_SAME_BAR_CONSERVATIVE_STOP"
            break
        if hit_stop:
            exit_r = -1.0
            exit_ts = row["timestamp"]
            exit_reason = "STOP_LOSS"
            break
        if hit_target:
            exit_r = float(rr)
            exit_ts = row["timestamp"]
            exit_reason = "TAKE_PROFIT"
            break
    else:
        last = df.iloc[min(len(df) - 1, next_idx + max_hold_bars)]
        close = float(last["close"])
        exit_ts = last["timestamp"]
        if side == "LONG":
            exit_r = max(-1.0, min(float(rr), (close - entry) / atr))
        else:
            exit_r = max(-1.0, min(float(rr), (entry - close) / atr))
    return {
        "entry_timestamp": str(entry_row["timestamp"]),
        "exit_timestamp": str(exit_ts),
        "side": side,
        "entry_price": entry,
        "stop_price": stop,
        "target_price": target,
        "r_multiple": float(exit_r),
        "mfe_r": float(best_r),
        "mae_r": float(worst_r),
        "exit_reason": exit_reason,
        "entry_regime": str(signal_row.get("market_regime", "UNKNOWN")),
    }


def _run_single_experiment(root: Path, exp: Any) -> StrategyExperimentMetrics:
    df = _load_price_frame(root, exp.timeframe)
    max_hold = MAX_HOLD_BARS.get(exp.timeframe, 48)
    trades: List[Dict[str, Any]] = []
    for i in range(30, len(df) - 2):
        row = df.iloc[i]
        if not _price_structure_signal(row, exp.side):
            continue
        if exp.permission_mode == "research_signal_v2_permission_gate" and not _permission_gate_allows(row, exp.side):
            continue
        trade = _simulate_trade(df, i, exp.side, exp.rr, max_hold)
        if trade:
            trades.append(trade)
    metrics = _compute_metrics(trades, df, exp)
    return metrics


def _compute_metrics(trades: List[Dict[str, Any]], df: pd.DataFrame, exp: Any) -> StrategyExperimentMetrics:
    total = len(trades)
    r_values = [float(t["r_multiple"]) for t in trades]
    wins = [r for r in r_values if r > 0]
    losses = [r for r in r_values if r < 0]
    gross_profit = sum(wins)
    gross_loss = abs(sum(losses))
    profit_factor = gross_profit / gross_loss if gross_loss > 0 else (999.0 if gross_profit > 0 else 0.0)
    win_rate = len(wins) / total if total else 0.0
    avg_r = sum(r_values) / total if total else 0.0
    expectancy_r = avg_r
    mfe_r = sum(float(t["mfe_r"]) for t in trades) / total if total else 0.0
    mae_r = sum(float(t["mae_r"]) for t in trades) / total if total else 0.0
    equity = 100.0
    peak = equity
    max_dd = 0.0
    for r in r_values:
        equity *= 1 + (r * 0.01)
        peak = max(peak, equity)
        if peak > 0:
            max_dd = min(max_dd, (equity - peak) / peak * 100)
    days = max((df["timestamp"].iloc[-1] - df["timestamp"].iloc[0]).total_seconds() / 86400, 1.0)
    freq = total / days
    by_regime: Dict[str, Any] = {}
    for regime in sorted({str(t["entry_regime"]) for t in trades}):
        group = [t for t in trades if str(t["entry_regime"]) == regime]
        gr = [float(t["r_multiple"]) for t in group]
        by_regime[regime] = {
            "trades": len(group),
            "win_rate": sum(1 for r in gr if r > 0) / len(gr) if gr else 0.0,
            "average_r": sum(gr) / len(gr) if gr else 0.0,
        }
    min_trades = MIN_TRADE_COUNT_BY_TIMEFRAME.get(exp.timeframe, 8)
    status = "VALID_SAMPLE" if total >= min_trades else "LOW_SAMPLE_WARNING"
    reason = "minimum sample satisfied" if total >= min_trades else f"trade count {total} below preferred minimum {min_trades}"
    return StrategyExperimentMetrics(
        experiment_id=exp.experiment_id,
        comparison_group=exp.comparison_group,
        timeframe=exp.timeframe,
        rr=float(exp.rr),
        side=exp.side,
        permission_mode=exp.permission_mode,
        total_trades=total,
        win_rate=float(win_rate),
        expectancy_r=float(expectancy_r),
        profit_factor=float(profit_factor),
        max_drawdown_pct=float(max_dd),
        average_r=float(avg_r),
        mfe_r=float(mfe_r),
        mae_r=float(mae_r),
        trade_frequency_per_day=float(freq),
        by_side={exp.side: {"trades": total, "win_rate": float(win_rate), "average_r": float(avg_r)}},
        by_market_regime=by_regime,
        status=status,
        status_reason=reason,
    )


def _compare(metrics: List[StrategyExperimentMetrics]) -> List[StrategyComparisonResult]:
    by_group: Dict[str, List[StrategyExperimentMetrics]] = {}
    for item in metrics:
        by_group.setdefault(item.comparison_group, []).append(item)
    comparisons: List[StrategyComparisonResult] = []
    for group, items in sorted(by_group.items()):
        price = next((x for x in items if x.permission_mode == "price_structure_only"), None)
        perm = next((x for x in items if x.permission_mode == "research_signal_v2_permission_gate"), None)
        if not price or not perm:
            continue
        exp_delta = perm.expectancy_r - price.expectancy_r
        dd_delta = perm.max_drawdown_pct - price.max_drawdown_pct
        retention = perm.total_trades / price.total_trades if price.total_trades else 0.0
        if perm.total_trades == 0:
            preferred = "price_structure_only"
            conclusion = "permission gate removed all trades; needs threshold calibration"
        elif exp_delta >= 0 and dd_delta >= -2.5:
            preferred = "research_signal_v2_permission_gate"
            conclusion = "permission gate improved or preserved expectancy without material drawdown penalty"
        elif dd_delta > 2.0 and exp_delta > -0.05:
            preferred = "research_signal_v2_permission_gate"
            conclusion = "permission gate mainly reduced drawdown with acceptable expectancy tradeoff"
        else:
            preferred = "price_structure_only"
            conclusion = "permission gate did not improve this group under current proxy rules"
        comparisons.append(
            StrategyComparisonResult(
                comparison_group=group,
                timeframe=price.timeframe,
                rr=price.rr,
                side=price.side,
                price_structure_expectancy_r=price.expectancy_r,
                permission_gate_expectancy_r=perm.expectancy_r,
                expectancy_delta_r=float(exp_delta),
                price_structure_max_drawdown_pct=price.max_drawdown_pct,
                permission_gate_max_drawdown_pct=perm.max_drawdown_pct,
                drawdown_delta_pct=float(dd_delta),
                price_structure_total_trades=price.total_trades,
                permission_gate_total_trades=perm.total_trades,
                permission_gate_trade_retention=float(retention),
                preferred_mode=preferred,
                conclusion=conclusion,
            )
        )
    return comparisons


def _render_markdown(result: Step203StrategyMatrixExecutionResult, comparisons: List[StrategyComparisonResult]) -> str:
    lines: List[str] = []
    lines.append("# Step203 v5 Strategy Backtest Matrix Execution")
    lines.append("")
    lines.append("## Status")
    lines.append(f"- Status: `{result.status}`")
    lines.append(f"- Experiments executed: {result.executed_backtest_count}/{result.experiment_count}")
    lines.append(f"- Comparison groups: {result.valid_comparison_count}/{result.comparison_group_count}")
    lines.append(f"- Backtest execution performed: {result.backtest_execution_performed}")
    lines.append(f"- Live order executed: {result.live_order_executed}")
    lines.append("")
    lines.append("## Matrix")
    lines.append(f"- Timeframes: {', '.join(result.timeframes)}")
    lines.append(f"- RR values: {', '.join(str(v) for v in result.rr_values)}")
    lines.append(f"- Sides: {', '.join(result.sides)}")
    lines.append(f"- Permission modes: {', '.join(result.permission_modes)}")
    lines.append("")
    lines.append("## Top candidates")
    for item in result.top_candidates[:10]:
        lines.append(
            f"- `{item['comparison_group']}` preferred `{item['preferred_mode']}` | "
            f"exp_delta={item['expectancy_delta_r']:.4f}, retention={item['permission_gate_trade_retention']:.2f}"
        )
    lines.append("")
    lines.append("## Risk notes")
    for note in result.risk_notes:
        lines.append(f"- {note}")
    lines.append("")
    lines.append("## First 8 comparison results")
    for comp in comparisons[:8]:
        lines.append(
            f"- `{comp.comparison_group}` {comp.side} RR {comp.rr}: "
            f"price_exp={comp.price_structure_expectancy_r:.4f}, "
            f"gate_exp={comp.permission_gate_expectancy_r:.4f}, preferred={comp.preferred_mode}"
        )
    lines.append("")
    return "\n".join(lines) + "\n"


def execute_strategy_backtest_matrix(root: str | Path, *, write_output: bool = True) -> Step203StrategyMatrixExecutionResult:
    root_path = Path(root).resolve()
    experiments = build_strategy_validation_experiments()
    metrics: List[StrategyExperimentMetrics] = []
    skipped = 0
    for exp in experiments:
        try:
            metrics.append(_run_single_experiment(root_path, exp))
        except Exception as exc:  # keep matrix execution robust; report failed rows instead of crashing all groups
            skipped += 1
            metrics.append(
                StrategyExperimentMetrics(
                    experiment_id=exp.experiment_id,
                    comparison_group=exp.comparison_group,
                    timeframe=exp.timeframe,
                    rr=float(exp.rr),
                    side=exp.side,
                    permission_mode=exp.permission_mode,
                    total_trades=0,
                    win_rate=0.0,
                    expectancy_r=0.0,
                    profit_factor=0.0,
                    max_drawdown_pct=0.0,
                    average_r=0.0,
                    mfe_r=0.0,
                    mae_r=0.0,
                    trade_frequency_per_day=0.0,
                    by_side={exp.side: {"trades": 0}},
                    by_market_regime={},
                    status="EXECUTION_FAILED",
                    status_reason=str(exc),
                )
            )
    comparisons = _compare(metrics)
    comparison_dicts = [c.to_dict() for c in comparisons]
    top = sorted(
        comparison_dicts,
        key=lambda x: (x["preferred_mode"] == "research_signal_v2_permission_gate", x["expectancy_delta_r"], x["permission_gate_trade_retention"]),
        reverse=True,
    )[:10]
    metrics_csv_path = root_path / "data/reports/step203_strategy_backtest_matrix_metrics.csv"
    metrics_json_path = root_path / "data/reports/step203_strategy_backtest_matrix_metrics.json"
    comparison_json_path = root_path / "data/reports/step203_strategy_backtest_matrix_comparisons.json"
    markdown_report_path = root_path / "data/reports/step203_strategy_backtest_matrix_report.md"
    latest_path = root_path / "storage/latest/step203_strategy_backtest_matrix_result.json"
    risk_notes = [
        "This is an execution of the Step201 matrix on available local BTC price CSV data only.",
        "ResearchSignal v2 permission gate is represented by a deterministic proxy filter until calibrated feature-store labels are available.",
        "Results are not production trading approval and must be followed by walk-forward and paper trading validation.",
        "Low-sample rows must not be promoted even if win rate is high.",
    ]
    result = Step203StrategyMatrixExecutionResult(
        status=STEP203_STATUS_OK,
        root=str(root_path),
        experiment_count=len(experiments),
        comparison_group_count=len({e.comparison_group for e in experiments}),
        metrics_csv_path=str(metrics_csv_path),
        metrics_json_path=str(metrics_json_path),
        comparison_json_path=str(comparison_json_path),
        markdown_report_path=str(markdown_report_path),
        timeframes=list(DEFAULT_TIMEFRAMES),
        rr_values=list(DEFAULT_RR_VALUES),
        permission_modes=list(DEFAULT_PERMISSION_MODES),
        sides=list(DEFAULT_SIDES),
        executed_backtest_count=sum(1 for m in metrics if m.status != "EXECUTION_FAILED"),
        skipped_backtest_count=skipped,
        valid_comparison_count=len(comparisons),
        top_candidates=top,
        risk_notes=risk_notes,
        backtest_execution_performed=True,
        external_api_call_performed=False,
        live_order_executed=False,
        real_adapter_call_performed=False,
        telegram_real_send=False,
        production_cutover_executable=False,
        live_mode_enable_allowed=False,
    )
    result.result_sha256 = _sha256_text(_canonical_json(_result_hash_payload(result)))
    if write_output:
        metrics_payload = [m.to_dict() for m in metrics]
        metrics_csv_path.parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(metrics_payload).to_csv(metrics_csv_path, index=False)
        _write_json(metrics_json_path, {"metrics": metrics_payload})
        _write_json(comparison_json_path, {"comparisons": comparison_dicts})
        markdown_report_path.write_text(_render_markdown(result, comparisons), encoding="utf-8")
        _write_json(latest_path, result.to_dict())
    return result


def validate_strategy_backtest_matrix(root: str | Path) -> Step203ValidationResult:
    root_path = Path(root).resolve()
    result_path = root_path / "storage/latest/step203_strategy_backtest_matrix_result.json"
    failures: List[str] = []
    if not result_path.exists():
        failures.append("missing step203 latest result")
        return Step203ValidationResult(
            status="STEP203_V5_STRATEGY_BACKTEST_MATRIX_VALIDATION_FAILED",
            result_path=str(result_path),
            result_hash_valid=False,
            metrics_csv_exists=False,
            metrics_json_exists=False,
            comparison_json_exists=False,
            markdown_report_exists=False,
            has_48_experiments=False,
            has_24_comparison_groups=False,
            has_permission_gate_comparison=False,
            has_long_and_short=False,
            backtest_execution_performed=False,
            no_external_api_calls=False,
            no_live_side_effects=False,
            blocking_failure_count=1,
            blocking_failures=failures,
        )
    payload = json.loads(result_path.read_text(encoding="utf-8"))
    given_hash = payload.get("result_sha256", "")
    hash_payload = dict(payload)
    hash_payload.pop("result_sha256", None)
    result_hash_valid = given_hash == _sha256_text(_canonical_json(hash_payload))
    checks = {
        "metrics_csv_exists": Path(payload.get("metrics_csv_path", "")).exists(),
        "metrics_json_exists": Path(payload.get("metrics_json_path", "")).exists(),
        "comparison_json_exists": Path(payload.get("comparison_json_path", "")).exists(),
        "markdown_report_exists": Path(payload.get("markdown_report_path", "")).exists(),
        "has_48_experiments": payload.get("experiment_count") == 48,
        "has_24_comparison_groups": payload.get("comparison_group_count") == 24 and payload.get("valid_comparison_count") == 24,
        "has_permission_gate_comparison": "research_signal_v2_permission_gate" in payload.get("permission_modes", []),
        "has_long_and_short": set(payload.get("sides", [])) == {"LONG", "SHORT"},
        "backtest_execution_performed": payload.get("backtest_execution_performed") is True,
        "no_external_api_calls": payload.get("external_api_call_performed") is False,
        "no_live_side_effects": all(
            payload.get(k) is False
            for k in [
                "live_order_executed",
                "real_adapter_call_performed",
                "telegram_real_send",
                "production_cutover_executable",
                "live_mode_enable_allowed",
            ]
        ),
    }
    if not result_hash_valid:
        failures.append("result hash invalid")
    for name, ok in checks.items():
        if not ok:
            failures.append(name)
    return Step203ValidationResult(
        status=STEP203_VALIDATION_OK if not failures else "STEP203_V5_STRATEGY_BACKTEST_MATRIX_VALIDATION_FAILED",
        result_path=str(result_path),
        result_hash_valid=result_hash_valid,
        blocking_failure_count=len(failures),
        blocking_failures=failures,
        **checks,
    )
