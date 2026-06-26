from __future__ import annotations

import hashlib
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Iterable, Mapping

from crypto_ai_system.trading.permission_gate import evaluate_trade_permission
from crypto_ai_system.venue.source_policy import evaluate_source_policy
from crypto_ai_system.venue.venue_health_monitor import evaluate_venue_health
from crypto_ai_system.venue.venue_market_snapshot_schema import normalize_venue_snapshot


PASS = "PASS"
FAIL = "FAIL"
WARN = "WARN"


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _to_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        return float(value)
    except Exception:
        return default


def _to_bool(value: Any, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    return str(value).strip().lower() in {"1", "true", "yes", "y", "on", "allowed", "pass"}


def _cfg_get(cfg: Any, path: str, default: Any) -> Any:
    if cfg is None:
        return default
    getter = getattr(cfg, "get", None)
    if callable(getter):
        try:
            return getter(path, default)
        except Exception:
            return default
    if isinstance(cfg, Mapping):
        node: Any = cfg
        for part in path.split("."):
            if not isinstance(node, Mapping) or part not in node:
                return default
            node = node[part]
        return node
    return default


def _as_list(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    if isinstance(value, tuple) or isinstance(value, set):
        return list(value)
    return [value]


def _clean_reasons(values: Iterable[Any]) -> list[str]:
    return sorted({str(v) for v in values if str(v)})


def _candidate_side(candidate: Mapping[str, Any], research_signal: Mapping[str, Any]) -> str:
    side = str(candidate.get("side") or candidate.get("entry_side") or research_signal.get("entry_side") or research_signal.get("side") or "FLAT").upper()
    if side in {"BUY", "LONG"}:
        return "LONG"
    if side in {"SELL", "SHORT"}:
        return "SHORT"
    return "FLAT"


def _is_live_mode(mode: str) -> bool:
    return str(mode).lower() in {"limited_live", "live"}


@dataclass(frozen=True)
class GateResult:
    name: str
    passed: bool
    status: str
    block_reasons: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class OrderIntent:
    order_intent_id: str
    created_at: str
    status: str
    mode: str
    venue: str
    backup_venue: str | None
    canonical_symbol: str
    execution_symbol: str
    side: str
    order_type: str
    quantity: float
    entry_price: float
    stop_loss: float | None
    take_profit: float | None
    risk_level: str
    position_size_multiplier: float
    strategy_id: str
    strategy_version: str
    research_signal_id: str | None
    idempotency_key: str
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ProductionEntryGateDecision:
    production_entry_gate_applied: bool
    order_intent_allowed: bool
    status: str
    mode: str
    side: str
    selected_venue: str | None
    backup_venue: str | None
    risk_level: str
    position_size_multiplier: float
    gate_results: list[dict[str, Any]]
    block_reasons: list[str]
    warnings: list[str]
    order_intent: dict[str, Any] | None
    research_signal_id: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class ProductionEntryGate:
    """v4 Production Entry Gate.

    This gate is deliberately stricter than the Step163 ResearchSignal gate. It
    does not place orders. It only decides whether an Entry Candidate may be
    converted into a normalized OrderIntent that future adapters can consume.
    """

    def __init__(self, cfg: Any = None) -> None:
        self.cfg = cfg

    def evaluate(
        self,
        *,
        entry_candidate: Mapping[str, Any] | None,
        research_signal: Mapping[str, Any] | None,
        venue_snapshots: Iterable[Mapping[str, Any]] | None = None,
        risk_state: Mapping[str, Any] | None = None,
        execution_state: Mapping[str, Any] | None = None,
        mode: str = "paper",
    ) -> ProductionEntryGateDecision:
        candidate = dict(entry_candidate or {})
        signal = dict(research_signal or {})
        risk = dict(risk_state or {})
        execution = dict(execution_state or {})
        mode = str(mode or candidate.get("mode") or signal.get("mode") or "paper").lower()
        side = _candidate_side(candidate, signal)

        permission = evaluate_trade_permission(signal, cfg=self.cfg)
        selected_venue = str(candidate.get("preferred_venue") or permission.preferred_venue or signal.get("preferred_venue") or "") or None
        backup_venue = str(candidate.get("backup_venue") or permission.backup_venue or signal.get("backup_venue") or "") or None

        gate_results: list[GateResult] = []
        gate_results.append(self.data_quality_gate(candidate, signal, selected_venue, mode))
        gate_results.append(self.venue_consensus_gate(venue_snapshots or [], selected_venue))
        gate_results.append(self.liquidity_gate(venue_snapshots or [], selected_venue))
        gate_results.append(self.research_signal_gate(candidate, signal, permission, side))
        gate_results.append(self.strategy_condition_gate(candidate, signal, side, mode))
        gate_results.append(self.risk_guard(candidate, signal, risk))
        gate_results.append(self.execution_guard(candidate, signal, execution, mode))

        blocks = _clean_reasons(reason for gate in gate_results for reason in gate.block_reasons)
        warnings = _clean_reasons(reason for gate in gate_results for reason in gate.warnings)
        passed_all = all(g.passed for g in gate_results) and not blocks
        risk_level = str(permission.risk_level or signal.get("risk_level") or "normal").lower()
        if blocks:
            risk_level = "blocked"
        multiplier = float(permission.position_size_multiplier if passed_all else 0.0)

        order_intent = self._build_order_intent(candidate, signal, permission, selected_venue, backup_venue, mode, side) if passed_all else None
        status = "ORDER_INTENT_READY" if order_intent else "BLOCKED_BY_PRODUCTION_ENTRY_GATE"
        return ProductionEntryGateDecision(
            production_entry_gate_applied=True,
            order_intent_allowed=bool(order_intent),
            status=status,
            mode=mode,
            side=side if order_intent else "FLAT",
            selected_venue=selected_venue,
            backup_venue=backup_venue,
            risk_level=risk_level,
            position_size_multiplier=multiplier,
            gate_results=[g.to_dict() for g in gate_results],
            block_reasons=blocks,
            warnings=warnings,
            order_intent=order_intent.to_dict() if order_intent else None,
            research_signal_id=permission.research_signal_id or (str(signal.get("signal_id")) if signal.get("signal_id") else None),
        )

    def data_quality_gate(self, candidate: Mapping[str, Any], signal: Mapping[str, Any], selected_venue: str | None, mode: str) -> GateResult:
        source = str(candidate.get("execution_source") or candidate.get("data_source") or signal.get("execution_source") or signal.get("data_source") or "unknown")
        venue = str(selected_venue or candidate.get("execution_venue") or signal.get("preferred_venue") or "unknown")
        policy = evaluate_source_policy(
            source=source,
            venue=venue,
            mode=mode,
            venue_live_allowed=_to_bool(candidate.get("venue_live_allowed"), _to_bool(signal.get("venue_live_allowed"), False)),
            data_fresh=_to_bool(candidate.get("data_fresh"), _to_bool(signal.get("data_fresh"), True)),
            is_fallback=_to_bool(candidate.get("is_fallback") or signal.get("is_fallback"), False),
            is_sample=_to_bool(candidate.get("is_sample") or signal.get("is_sample"), False),
            is_synthetic=_to_bool(candidate.get("is_synthetic") or signal.get("is_synthetic"), False),
            reconciliation_ok=_to_bool(candidate.get("reconciliation_ok"), _to_bool(signal.get("reconciliation_ok"), True)),
            kill_switch_active=_to_bool(candidate.get("kill_switch_active") or signal.get("kill_switch_active"), False),
        )
        passed = bool(policy.order_intent_allowed)
        return GateResult(
            name="DataQualityGate",
            passed=passed,
            status=PASS if passed else FAIL,
            block_reasons=list(policy.block_reasons),
            warnings=list(policy.warnings),
            details=policy.to_dict(),
        )

    def _health_items(self, venue_snapshots: Iterable[Mapping[str, Any]], selected_venue: str | None) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        for raw in venue_snapshots:
            try:
                status = evaluate_venue_health(raw, mode="paper").to_dict()
                items.append(status)
            except Exception as exc:
                items.append({"venue": str(raw.get("venue", "unknown")) if isinstance(raw, Mapping) else "unknown", "healthy": False, "block_reasons": [f"VENUE_HEALTH_EVAL_ERROR:{exc}"]})
        if selected_venue and not any(str(x.get("venue")) == selected_venue for x in items):
            # Missing venue snapshot is a hard block for production entry.
            items.append({"venue": selected_venue, "healthy": False, "block_reasons": ["VENUE_SNAPSHOT_MISSING"]})
        return items

    def venue_consensus_gate(self, venue_snapshots: Iterable[Mapping[str, Any]], selected_venue: str | None) -> GateResult:
        snapshots = [normalize_venue_snapshot(x).to_dict() for x in venue_snapshots]
        if not snapshots:
            return GateResult("VenueConsensusGate", False, FAIL, ["VENUE_DATA_MISSING"], [], {})
        primary = None
        for snap in snapshots:
            if str(snap.get("venue")) == str(selected_venue):
                primary = snap
                break
        primary = primary or snapshots[0]
        primary_price = _to_float(primary.get("mid_price") or primary.get("mark_price"))
        prices = [_to_float(x.get("mid_price") or x.get("mark_price")) for x in snapshots if _to_float(x.get("mid_price") or x.get("mark_price")) > 0]
        if primary_price <= 0 or not prices:
            return GateResult("VenueConsensusGate", False, FAIL, ["INVALID_PRICE_SNAPSHOT"], [], {"selected_venue": selected_venue})
        max_div_bps = _to_float(_cfg_get(self.cfg, "production_entry_gate.max_price_divergence_bps", 15.0), 15.0)
        max_observed = max(abs(primary_price - p) / primary_price * 10000.0 for p in prices)
        passed = max_observed <= max_div_bps
        return GateResult(
            "VenueConsensusGate",
            passed,
            PASS if passed else FAIL,
            [] if passed else ["PRICE_DIVERGENCE"],
            [],
            {"selected_venue": selected_venue or primary.get("venue"), "max_price_divergence_bps": round(max_observed, 6), "tolerance_bps": max_div_bps},
        )

    def liquidity_gate(self, venue_snapshots: Iterable[Mapping[str, Any]], selected_venue: str | None) -> GateResult:
        items = self._health_items(venue_snapshots, selected_venue)
        selected = None
        for item in items:
            if str(item.get("venue")) == str(selected_venue):
                selected = item
                break
        selected = selected or (items[0] if items else None)
        if not selected:
            return GateResult("LiquidityGate", False, FAIL, ["VENUE_DATA_MISSING"], [], {})
        reasons = list(selected.get("block_reasons") or [])
        hard = [r for r in reasons if r in {"SPREAD_TOO_WIDE", "DEPTH_INSUFFICIENT", "ORDERBOOK_STALE", "INVALID_PRICE_SNAPSHOT", "DUSD_RISK", "VENUE_SNAPSHOT_MISSING"}]
        passed = bool(selected.get("healthy", False)) and not hard
        details = {
            "venue": selected.get("venue"),
            "spread_bps": selected.get("spread_bps"),
            "depth_notional": selected.get("depth_notional"),
            "score": selected.get("score"),
        }
        return GateResult("LiquidityGate", passed, PASS if passed else FAIL, _clean_reasons(hard or reasons), list(selected.get("warnings") or []), details)

    def research_signal_gate(self, candidate: Mapping[str, Any], signal: Mapping[str, Any], permission: Any, side: str) -> GateResult:
        reasons: list[str] = []
        if not permission.permission_gate_applied:
            reasons.append("RESEARCH_SIGNAL_V2_NOT_AVAILABLE")
        if not permission.entry_allowed or not permission.allow_new_position:
            reasons.append("RESEARCH_SIGNAL_DISALLOWS_NEW_POSITION")
        if side == "LONG" and not permission.allow_long:
            reasons.append("RESEARCH_SIGNAL_DISALLOWS_LONG")
        if side == "SHORT" and not permission.allow_short:
            reasons.append("RESEARCH_SIGNAL_DISALLOWS_SHORT")
        if side not in {"LONG", "SHORT"}:
            reasons.append("RESEARCH_SIGNAL_NO_DIRECTIONAL_ENTRY")
        if str(permission.risk_level).lower() == "blocked":
            reasons.append("RESEARCH_SIGNAL_RISK_LEVEL_BLOCKED")
        reasons.extend(permission.block_reasons)
        warnings = list(permission.risk_warnings)
        passed = not _clean_reasons(reasons)
        return GateResult("ResearchSignalGate", passed, PASS if passed else FAIL, _clean_reasons(reasons), _clean_reasons(warnings), permission.to_dict())

    def strategy_condition_gate(self, candidate: Mapping[str, Any], signal: Mapping[str, Any], side: str, mode: str) -> GateResult:
        strategy_id = str(candidate.get("strategy_id") or signal.get("strategy_id") or "UNKNOWN").upper()
        reasons: list[str] = []
        warnings: list[str] = []
        condition_ok = _to_bool(candidate.get("strategy_condition_satisfied"), True)
        if not condition_ok:
            reasons.append("STRATEGY_CONDITION_NOT_SATISFIED")

        # v4 policy: candidate strategy rules are preserved, but production entry
        # requires explicit confirmation fields before creating an OrderIntent.
        if side == "LONG":
            if strategy_id in {"LONG_MAIN", "LONG_MAIN_PROD", "LONG_STABLE", "LONG_STABLE_PROD"}:
                if not _to_bool(candidate.get("regular_bullish_signal"), _to_bool(candidate.get("regular_bullish"), True)):
                    reasons.append("LONG_REQUIRES_REGULAR_BULLISH_SIGNAL")
                if not _to_bool(candidate.get("close_above_ema50"), True):
                    reasons.append("LONG_REQUIRES_CLOSE_ABOVE_EMA50")
                if str(candidate.get("mtf_bias") or signal.get("mtf_bias") or "neutral").lower() == "bearish":
                    reasons.append("LONG_BLOCKED_BY_4H_BEARISH_BIAS")
            elif strategy_id in {"LONG_SUPPORT"}:
                if _is_live_mode(mode):
                    reasons.append("LONG_SUPPORT_LIVE_INITIAL_PAPER_ONLY")
                else:
                    warnings.append("LONG_SUPPORT_REDUCED_OR_PAPER_ONLY")
            elif strategy_id in {"AGGRESSIVE_LONG_RR", "AGGRESSIVE_LONG"}:
                reasons.append("AGGRESSIVE_LONG_RR_PAPER_ONLY") if _is_live_mode(mode) else warnings.append("AGGRESSIVE_LONG_RR_PAPER_ONLY")
        elif side == "SHORT":
            if strategy_id in {"SHORT_MAIN", "SHORT_MAIN_PROD", "SHORT_STRICT"}:
                if not _to_bool(candidate.get("ema20_rejection"), True):
                    reasons.append("SHORT_REQUIRES_EMA20_REJECTION")
                if _is_live_mode(mode) and not _to_bool(candidate.get("ema5_below_ema20"), False):
                    reasons.append("SHORT_FULL_SIZE_REQUIRES_EMA5_BELOW_EMA20")
                if str(candidate.get("mtf_bias") or signal.get("mtf_bias") or "neutral").lower() == "bullish":
                    reasons.append("SHORT_BLOCKED_BY_4H_BULLISH_BIAS")
        else:
            reasons.append("NO_ENTRY_SIDE_FOR_STRATEGY")

        # Production strategy version policy: live modes require approved_live.
        strategy_status_default = "candidate_created" if _is_live_mode(mode) else "approved_live"
        strategy_status = str(candidate.get("strategy_status") or signal.get("strategy_status") or strategy_status_default).lower()
        if _is_live_mode(mode) and strategy_status != "approved_live":
            reasons.append("STRATEGY_VERSION_NOT_APPROVED_LIVE")
        passed = not _clean_reasons(reasons)
        return GateResult("StrategyConditionGate", passed, PASS if passed else FAIL, _clean_reasons(reasons), _clean_reasons(warnings), {"strategy_id": strategy_id, "strategy_status": strategy_status})

    def risk_guard(self, candidate: Mapping[str, Any], signal: Mapping[str, Any], risk_state: Mapping[str, Any]) -> GateResult:
        reasons: list[str] = []
        max_daily_loss_pct = _to_float(_cfg_get(self.cfg, "production_entry_gate.max_daily_loss_pct", 3.0), 3.0)
        max_open_positions = int(_to_float(_cfg_get(self.cfg, "production_entry_gate.max_open_positions", 1), 1))
        max_consecutive_losses = int(_to_float(_cfg_get(self.cfg, "production_entry_gate.max_consecutive_losses", 3), 3))
        max_leverage = _to_float(_cfg_get(self.cfg, "production_entry_gate.max_leverage", 3.0), 3.0)
        if _to_float(risk_state.get("daily_loss_pct"), 0.0) >= max_daily_loss_pct:
            reasons.append("MAX_DAILY_LOSS_REACHED")
        if int(_to_float(risk_state.get("open_positions"), 0)) >= max_open_positions:
            reasons.append("MAX_OPEN_POSITION_REACHED")
        if int(_to_float(risk_state.get("consecutive_losses"), 0)) >= max_consecutive_losses:
            reasons.append("MAX_CONSECUTIVE_LOSS_REACHED")
        if _to_float(candidate.get("leverage"), _to_float(signal.get("leverage"), 1.0)) > max_leverage:
            reasons.append("MAX_LEVERAGE_EXCEEDED")
        passed = not reasons
        return GateResult("RiskGuard", passed, PASS if passed else FAIL, _clean_reasons(reasons), [], {"daily_loss_pct": risk_state.get("daily_loss_pct", 0), "open_positions": risk_state.get("open_positions", 0)})

    def execution_guard(self, candidate: Mapping[str, Any], signal: Mapping[str, Any], execution_state: Mapping[str, Any], mode: str) -> GateResult:
        reasons: list[str] = []
        warnings: list[str] = []
        if _to_bool(execution_state.get("kill_switch_active") or candidate.get("kill_switch_active") or signal.get("kill_switch_active"), False):
            reasons.append("KILL_SWITCH_ACTIVE")
        if not _to_bool(execution_state.get("reconciliation_ok"), _to_bool(candidate.get("reconciliation_ok"), True)):
            reasons.append("RECONCILIATION_MISMATCH")
        if _to_bool(execution_state.get("duplicate_candle_signal") or candidate.get("duplicate_candle_signal"), False):
            reasons.append("SKIPPED_DUPLICATE_SIGNAL")
        if not candidate.get("idempotency_key"):
            warnings.append("IDEMPOTENCY_KEY_AUTOGENERATED")
        if _is_live_mode(mode) and not _to_bool(execution_state.get("operator_approved"), False):
            reasons.append("LIVE_ORDER_REQUIRES_OPERATOR_APPROVAL")
        passed = not reasons
        return GateResult("ExecutionGuard", passed, PASS if passed else FAIL, _clean_reasons(reasons), _clean_reasons(warnings), dict(execution_state))

    def _build_order_intent(self, candidate: Mapping[str, Any], signal: Mapping[str, Any], permission: Any, selected_venue: str | None, backup_venue: str | None, mode: str, side: str) -> OrderIntent:
        symbol = str(candidate.get("canonical_symbol") or signal.get("symbol") or signal.get("canonical_symbol") or "BTC-PERP")
        execution_symbol = str(candidate.get("execution_symbol") or candidate.get("market") or signal.get("exchange_market") or symbol)
        qty = _to_float(candidate.get("quantity") or candidate.get("qty"), _to_float(candidate.get("planned_qty"), 0.0))
        entry_price = _to_float(candidate.get("entry_price") or candidate.get("entry_reference") or signal.get("close"), 0.0)
        stop_loss = candidate.get("stop_loss") if candidate.get("stop_loss") is not None else candidate.get("initial_stop")
        take_profit = candidate.get("take_profit") if candidate.get("take_profit") is not None else candidate.get("tp2")
        strategy_id = str(candidate.get("strategy_id") or signal.get("strategy_id") or "UNKNOWN")
        strategy_version = str(candidate.get("strategy_version") or signal.get("strategy_version") or "v0.0.0")
        idempotency_key = str(candidate.get("idempotency_key") or self._idempotency_key(symbol, side, selected_venue, strategy_id, signal.get("signal_id")))
        intent_id = hashlib.sha1(f"{idempotency_key}|{entry_price}|{qty}".encode("utf-8")).hexdigest()[:20]
        return OrderIntent(
            order_intent_id=f"oi_{intent_id}",
            created_at=_utc_now(),
            status="CREATED",
            mode=mode,
            venue=str(selected_venue or "unknown"),
            backup_venue=backup_venue,
            canonical_symbol=symbol,
            execution_symbol=execution_symbol,
            side=side,
            order_type=str(candidate.get("order_type") or "MARKET").upper(),
            quantity=max(0.0, qty),
            entry_price=entry_price,
            stop_loss=None if stop_loss is None else _to_float(stop_loss),
            take_profit=None if take_profit is None else _to_float(take_profit),
            risk_level=str(permission.risk_level),
            position_size_multiplier=float(permission.position_size_multiplier),
            strategy_id=strategy_id,
            strategy_version=strategy_version,
            research_signal_id=permission.research_signal_id or (str(signal.get("signal_id")) if signal.get("signal_id") else None),
            idempotency_key=idempotency_key,
            metadata={
                "entry_gate_version": "step170_v4_production_entry_gate",
                "permission_gate_applied": permission.permission_gate_applied,
                "exchange_execution_score": permission.exchange_execution_score,
            },
        )

    def _idempotency_key(self, symbol: str, side: str, venue: str | None, strategy_id: str, signal_id: Any) -> str:
        raw = f"{symbol}|{side}|{venue}|{strategy_id}|{signal_id or _utc_now()}"
        return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:24]


def evaluate_production_entry_gate(
    entry_candidate: Mapping[str, Any] | None,
    research_signal: Mapping[str, Any] | None,
    *,
    venue_snapshots: Iterable[Mapping[str, Any]] | None = None,
    risk_state: Mapping[str, Any] | None = None,
    execution_state: Mapping[str, Any] | None = None,
    mode: str = "paper",
    cfg: Any = None,
) -> dict[str, Any]:
    return ProductionEntryGate(cfg).evaluate(
        entry_candidate=entry_candidate,
        research_signal=research_signal,
        venue_snapshots=venue_snapshots,
        risk_state=risk_state,
        execution_state=execution_state,
        mode=mode,
    ).to_dict()
