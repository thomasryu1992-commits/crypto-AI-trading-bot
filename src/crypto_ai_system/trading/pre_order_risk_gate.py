from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Mapping

from crypto_ai_system.utils.audit import utc_now_canonical
from crypto_ai_system.trading.order_id_chain import risk_gate_id_from_payload

PRE_ORDER_RISK_GATE_VERSION = "step271_pre_order_risk_gate_canonical_id_chain_v1"


@dataclass
class PreOrderRiskGateResult:
    risk_gate_id: str
    decision_id: str
    research_signal_id: str
    profile_id: str
    approved: bool
    risk_level: str
    allow_new_position: bool
    allow_long: bool
    allow_short: bool
    block_reasons: list[str] = field(default_factory=list)
    reduce_reasons: list[str] = field(default_factory=list)
    gate_version: str = PRE_ORDER_RISK_GATE_VERSION
    created_at_utc: str = field(default_factory=utc_now_canonical)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _as_bool(value: Any) -> bool:
    return value is True or str(value).strip().lower() in {"1", "true", "yes", "y", "on"}


def evaluate_pre_order_risk_gate(
    *,
    decision: Mapping[str, Any],
    research_signal: Mapping[str, Any],
    profile: Mapping[str, Any],
    runtime_state: Mapping[str, Any] | None = None,
    market_state: Mapping[str, Any] | None = None,
    gate_config: Mapping[str, Any] | None = None,
) -> PreOrderRiskGateResult:
    """Evaluate the canonical Step268 pre-order risk gate.

    This function never submits orders. It only returns permission metadata for
    shadow/paper review chains and future signed testnet/live blockers.
    """
    runtime = dict(runtime_state or {})
    market = dict(market_state or {})
    config = dict(gate_config or {})
    blocks: list[str] = []
    reduces: list[str] = []

    decision_id = str(decision.get("decision_id") or decision.get("id") or "")
    research_signal_id = str(research_signal.get("research_signal_id") or research_signal.get("signal_id") or "")
    profile_id = str(profile.get("profile_id") or research_signal.get("profile_id") or "")

    if not decision_id:
        blocks.append("CHAIN_DECISION_ID_MISSING_BLOCKED")
    if not research_signal_id:
        blocks.append("CHAIN_RESEARCH_SIGNAL_ID_MISSING_BLOCKED")
    if not profile_id:
        blocks.append("CHAIN_PROFILE_ID_MISSING_BLOCKED")

    if not _as_bool(profile.get("approved")):
        blocks.append("APPROVED_PROFILE_GATE_BLOCKED")
    expected_hash = profile.get("profile_sha256") or profile.get("profile_hash")
    actual_hash = research_signal.get("profile_sha256") or research_signal.get("profile_hash") or profile.get("actual_profile_sha256")
    if expected_hash and actual_hash and expected_hash != actual_hash:
        blocks.append("PROFILE_HASH_GATE_BLOCKED")
    if expected_hash and not actual_hash and config.get("require_profile_hash", True) is True:
        blocks.append("PROFILE_HASH_MISSING_BLOCKED")

    if research_signal.get("stale") is True or research_signal.get("data_stale") is True or market.get("stale") is True:
        blocks.append("DATA_FRESHNESS_GATE_BLOCKED")
    if research_signal.get("sample_used") is True or market.get("sample_used") is True:
        blocks.append("SAMPLE_DATA_GATE_BLOCKED")
    if research_signal.get("synthetic_used") is True or market.get("synthetic_used") is True:
        blocks.append("SYNTHETIC_DATA_GATE_BLOCKED")
    if research_signal.get("fallback_used") is True or market.get("fallback_used") is True:
        blocks.append("FALLBACK_DATA_GATE_BLOCKED")

    stage = str(config.get("stage") or runtime.get("stage") or "paper").strip().lower()
    candidate_mode = stage in {"signed_testnet", "testnet", "live_canary", "live", "live_scaled"} or _as_bool(config.get("promotion_candidate"))
    if research_signal.get("stale_optional_data") is True:
        blocks.append("OPTIONAL_DATA_STALE_GATE_BLOCKED")
    if candidate_mode and research_signal.get("missing_optional_data_neutral") is True:
        blocks.append("OPTIONAL_DATA_MISSING_LIVE_CANDIDATE_BLOCKED")
    if candidate_mode and research_signal.get("live_candidate_eligible") is False:
        blocks.append("OPTIONAL_DATA_HEALTH_LIVE_CANDIDATE_BLOCKED")

    max_positions = int(config.get("max_open_positions", 1))
    if int(runtime.get("open_positions", 0)) >= max_positions:
        blocks.append("POSITION_LIMIT_GATE_BLOCKED")
    daily_loss_limit_r = float(config.get("daily_loss_limit_r", -2.0))
    if float(runtime.get("daily_pnl_r", 0.0)) <= daily_loss_limit_r:
        blocks.append("DAILY_LOSS_LIMIT_GATE_BLOCKED")
    max_consecutive_losses = int(config.get("max_consecutive_losses", 3))
    if int(runtime.get("consecutive_losses", 0)) >= max_consecutive_losses:
        blocks.append("MAX_CONSECUTIVE_LOSS_GATE_BLOCKED")

    max_spread_bps = float(config.get("max_spread_bps", 10.0))
    max_slippage_bps = float(config.get("max_slippage_bps", 15.0))
    if float(market.get("spread_bps", 0.0)) > max_spread_bps or float(market.get("slippage_bps", 0.0)) > max_slippage_bps:
        blocks.append("SPREAD_SLIPPAGE_GATE_BLOCKED")
    max_api_error_rate = float(config.get("max_api_error_rate", 0.05))
    if float(runtime.get("api_error_rate", 0.0)) > max_api_error_rate:
        blocks.append("API_ERROR_RATE_GATE_BLOCKED")
    if runtime.get("reconciliation_mismatch") is True:
        blocks.append("RECONCILIATION_MISMATCH_GATE_BLOCKED")
    if runtime.get("manual_kill_switch") is True:
        blocks.append("MANUAL_KILL_SWITCH_GATE_BLOCKED")

    tp = research_signal.get("trade_permission") if isinstance(research_signal.get("trade_permission"), Mapping) else {}
    allow_long = bool(tp.get("allow_long", decision.get("side") == "LONG"))
    allow_short = bool(tp.get("allow_short", decision.get("side") == "SHORT"))
    allow_new = bool(tp.get("allow_new_position", decision.get("side") in {"LONG", "SHORT"}))
    if tp.get("risk_level") == "reduced":
        reduces.append("RESEARCH_SIGNAL_REDUCED_RISK_LEVEL")
    if tp.get("risk_level") == "blocked":
        blocks.append("RESEARCH_SIGNAL_TRADE_PERMISSION_BLOCKED")

    approved = not blocks and allow_new and (allow_long or allow_short)
    risk_level = "blocked" if blocks else "reduced" if reduces else "normal"
    payload = {
        "decision_id": decision_id,
        "research_signal_id": research_signal_id,
        "profile_id": profile_id,
        "block_reasons": sorted(set(blocks)),
        "reduce_reasons": sorted(set(reduces)),
        "risk_level": risk_level,
        "gate_version": PRE_ORDER_RISK_GATE_VERSION,
    }
    return PreOrderRiskGateResult(
        risk_gate_id=risk_gate_id_from_payload(decision, research_signal, profile, payload),
        decision_id=decision_id,
        research_signal_id=research_signal_id,
        profile_id=profile_id,
        approved=approved,
        risk_level=risk_level,
        allow_new_position=approved,
        allow_long=approved and allow_long,
        allow_short=approved and allow_short,
        block_reasons=sorted(set(blocks)),
        reduce_reasons=sorted(set(reduces)),
    )
