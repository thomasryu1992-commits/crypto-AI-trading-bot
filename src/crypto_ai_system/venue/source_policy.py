from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Iterable, Mapping

from .venue_symbol_mapping import SUPPORTED_EXECUTION_VENUES

RESEARCH_ONLY_PREFIXES = (
    "price_data",
    "price_csv",
    "tradingview",
    "sample",
    "synthetic",
    "mock",
    "fallback",
)
OPTIONAL_RESEARCH_SOURCES = (
    "binance_futures",
    "coinmetrics",
    "defillama",
    "farside",
    "coinalyze",
)
EXECUTION_MODES = {"paper", "shadow", "limited_live", "live"}
LIVE_MODES = {"limited_live", "live"}


@dataclass(frozen=True)
class SourcePolicyDecision:
    source: str
    venue: str
    mode: str
    role: str
    live_order_source_allowed: bool
    paper_order_source_allowed: bool
    shadow_order_source_allowed: bool
    order_intent_allowed: bool
    block_reasons: tuple[str, ...]
    warnings: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["block_reasons"] = list(self.block_reasons)
        data["warnings"] = list(self.warnings)
        return data


def _as_bool(value: Any, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "y", "on", "allowed"}


def _clean_reason(values: Iterable[str]) -> tuple[str, ...]:
    return tuple(sorted({str(x) for x in values if str(x)}))


def _source_kind(source: str) -> str:
    low = str(source or "unknown").lower()
    if low in SUPPORTED_EXECUTION_VENUES or low.endswith("_live") or low.endswith("_market"):
        # extended_live / hyperliquid_market are venue execution/reference sources.
        venue = low.replace("_live", "").replace("_market", "")
        if venue in SUPPORTED_EXECUTION_VENUES:
            return "execution_venue"
    if low.startswith(RESEARCH_ONLY_PREFIXES):
        return "research_only"
    if low.startswith(OPTIONAL_RESEARCH_SOURCES):
        return "research_optional"
    if not low or low == "unknown":
        return "unknown"
    return "unapproved"


def evaluate_source_policy(
    *,
    source: str | None,
    venue: str | None = None,
    mode: str = "paper",
    venue_live_allowed: bool = False,
    data_fresh: bool = True,
    is_fallback: bool = False,
    is_sample: bool = False,
    is_synthetic: bool = False,
    reconciliation_ok: bool = True,
    kill_switch_active: bool = False,
    extra_block_reasons: Iterable[str] | None = None,
) -> SourcePolicyDecision:
    """Evaluate whether a data source can produce an OrderIntent.

    v4 rule: Price CSV, sample, fallback, mock, synthetic, and optional
    research collectors can support research/backtests, but must never become a
    live order source. Actual OrderIntent creation is limited to explicit venue
    sources from Extended, Hyperliquid, or StandX and is still blocked by stale
    data, reconciliation mismatch, or kill switch status.
    """
    src = str(source or "unknown").strip()
    ven = str(venue or src).replace("_live", "").replace("_market", "").lower().strip()
    run_mode = str(mode or "paper").lower().strip()
    if run_mode not in EXECUTION_MODES:
        run_mode = "paper"

    reasons = list(extra_block_reasons or [])
    warnings: list[str] = []
    kind = _source_kind(src)

    if ven not in SUPPORTED_EXECUTION_VENUES:
        reasons.append("UNSUPPORTED_EXECUTION_VENUE")

    if kind == "research_only" or is_fallback or is_sample or is_synthetic:
        reasons.append("RESEARCH_ONLY_SOURCE_CANNOT_CREATE_ORDER_INTENT")
    elif kind == "research_optional":
        reasons.append("OPTIONAL_RESEARCH_COLLECTOR_CANNOT_CREATE_ORDER_INTENT")
    elif kind == "unknown":
        reasons.append("UNKNOWN_DATA_SOURCE")
    elif kind == "unapproved":
        reasons.append("UNAPPROVED_EXECUTION_DATA_SOURCE")

    if not data_fresh:
        reasons.append("VENUE_STALE")
    if not reconciliation_ok:
        reasons.append("RECONCILIATION_MISMATCH")
    if kill_switch_active:
        reasons.append("KILL_SWITCH_ACTIVE")

    paper_allowed = kind == "execution_venue" and ven in SUPPORTED_EXECUTION_VENUES and not kill_switch_active and not any(
        r in reasons for r in ["RESEARCH_ONLY_SOURCE_CANNOT_CREATE_ORDER_INTENT", "OPTIONAL_RESEARCH_COLLECTOR_CANNOT_CREATE_ORDER_INTENT", "UNKNOWN_DATA_SOURCE", "UNAPPROVED_EXECUTION_DATA_SOURCE"]
    )
    shadow_allowed = paper_allowed and data_fresh and reconciliation_ok
    live_allowed = shadow_allowed and bool(venue_live_allowed)

    if run_mode in LIVE_MODES and not venue_live_allowed:
        reasons.append("VENUE_LIVE_NOT_APPROVED")
    if run_mode in LIVE_MODES and not live_allowed:
        warnings.append("LIVE_ORDER_BLOCKED_BY_SOURCE_POLICY")

    if run_mode == "paper":
        intent_allowed = paper_allowed and not reasons
    elif run_mode == "shadow":
        intent_allowed = shadow_allowed and not reasons
    else:
        intent_allowed = live_allowed and not reasons

    if intent_allowed and run_mode in {"paper", "shadow"}:
        warnings.append("NON_LIVE_ORDER_INTENT_ONLY")

    return SourcePolicyDecision(
        source=src,
        venue=ven,
        mode=run_mode,
        role=kind.upper(),
        live_order_source_allowed=bool(live_allowed and not reasons),
        paper_order_source_allowed=bool(paper_allowed and not reasons),
        shadow_order_source_allowed=bool(shadow_allowed and not reasons),
        order_intent_allowed=bool(intent_allowed),
        block_reasons=_clean_reason(reasons),
        warnings=_clean_reason(warnings),
    )


def can_create_live_order_intent(payload: Mapping[str, Any]) -> SourcePolicyDecision:
    return evaluate_source_policy(
        source=str(payload.get("data_source") or payload.get("source") or "unknown"),
        venue=str(payload.get("venue") or payload.get("execution_venue") or "unknown"),
        mode=str(payload.get("mode") or "live"),
        venue_live_allowed=_as_bool(payload.get("venue_live_allowed"), False),
        data_fresh=_as_bool(payload.get("data_fresh"), True),
        is_fallback=_as_bool(payload.get("is_fallback"), False),
        is_sample=_as_bool(payload.get("is_sample"), False),
        is_synthetic=_as_bool(payload.get("is_synthetic"), False),
        reconciliation_ok=_as_bool(payload.get("reconciliation_ok"), True),
        kill_switch_active=_as_bool(payload.get("kill_switch_active"), False),
        extra_block_reasons=payload.get("block_reasons") if isinstance(payload.get("block_reasons"), list) else None,
    )
