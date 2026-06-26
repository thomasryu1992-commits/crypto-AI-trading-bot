from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Iterable, Mapping


@dataclass(frozen=True)
class TradeLabel:
    label_id: str
    strategy_id: str
    strategy_version: str
    side: str
    decision_type: str
    rr: float | None = None
    net_r: float | None = None
    mfe: float | None = None
    mae: float | None = None
    hit_2r: bool = False
    hit_2_5r: bool = False
    hit_3r: bool = False
    hit_4r: bool = False
    tp_before_sl: bool | None = None
    timeout: bool = False
    false_block: bool = False
    loss_avoided: bool = False
    reduced_size: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _payload(row: Mapping[str, Any]) -> dict[str, Any]:
    return dict(row.get("payload") or {})


def _first(*values: Any, default: Any = None) -> Any:
    for value in values:
        if value not in (None, ""):
            return value
    return default


def _float(value: Any) -> float | None:
    try:
        if value in (None, ""):
            return None
        return float(value)
    except Exception:
        return None


def _strategy_fields(row: Mapping[str, Any]) -> tuple[str, str, str]:
    p = _payload(row)
    candidate = dict(p.get("entry_candidate") or {})
    return (
        str(_first(row.get("strategy_id"), p.get("strategy_id"), candidate.get("strategy_id"), default="UNKNOWN_STRATEGY")),
        str(_first(row.get("strategy_version"), p.get("strategy_version"), candidate.get("strategy_version"), default="v0.0.0")),
        str(_first(row.get("side"), p.get("side"), candidate.get("side"), default="UNKNOWN")),
    )


def label_from_outcome(outcome_row: Mapping[str, Any], signal_row: Mapping[str, Any] | None = None) -> TradeLabel:
    p = _payload(outcome_row)
    strategy_id, strategy_version, side = _strategy_fields(signal_row or outcome_row)
    net_r = _float(_first(outcome_row.get("net_r"), p.get("net_r"), p.get("gross_r")))
    mfe = _float(_first(outcome_row.get("mfe"), p.get("mfe"), p.get("MFE")))
    mae = _float(_first(outcome_row.get("mae"), p.get("mae"), p.get("MAE")))
    exit_reason = str(_first(outcome_row.get("exit_reason"), p.get("exit_reason"), default="")).upper()
    label_id = str(_first(outcome_row.get("record_id"), outcome_row.get("event_id"), p.get("order_intent_id"), default="outcome_label"))
    return TradeLabel(
        label_id=label_id,
        strategy_id=strategy_id,
        strategy_version=strategy_version,
        side=side,
        decision_type="EXECUTED",
        net_r=net_r,
        mfe=mfe,
        mae=mae,
        hit_2r=bool((mfe if mfe is not None else net_r or 0) >= 2.0),
        hit_2_5r=bool((mfe if mfe is not None else net_r or 0) >= 2.5),
        hit_3r=bool((mfe if mfe is not None else net_r or 0) >= 3.0),
        hit_4r=bool((mfe if mfe is not None else net_r or 0) >= 4.0),
        tp_before_sl=bool(net_r is not None and net_r > 0),
        timeout="TIMEOUT" in exit_reason,
        metadata={"source": "outcome_store"},
    )


def label_from_missed_trade(missed_row: Mapping[str, Any]) -> TradeLabel:
    p = _payload(missed_row)
    candidate = dict(p.get("entry_candidate") or {})
    strategy_id = str(_first(missed_row.get("strategy_id"), candidate.get("strategy_id"), p.get("strategy_id"), default="UNKNOWN_STRATEGY"))
    strategy_version = str(_first(missed_row.get("strategy_version"), candidate.get("strategy_version"), p.get("strategy_version"), default="v0.0.0"))
    side = str(_first(missed_row.get("side"), candidate.get("side"), p.get("side"), default="UNKNOWN"))
    hypothetical_r = _float(_first(missed_row.get("hypothetical_r"), p.get("hypothetical_r"), p.get("net_r")))
    false_block = bool(_first(missed_row.get("false_block"), p.get("false_block"), default=False))
    if hypothetical_r is not None:
        false_block = hypothetical_r > 0
    loss_avoided = bool(hypothetical_r is not None and hypothetical_r < 0)
    return TradeLabel(
        label_id=str(_first(missed_row.get("record_id"), missed_row.get("event_id"), default="missed_label")),
        strategy_id=strategy_id,
        strategy_version=strategy_version,
        side=side,
        decision_type=str(_first(missed_row.get("decision_type"), p.get("decision_type"), default="BLOCKED")),
        net_r=hypothetical_r,
        false_block=false_block,
        loss_avoided=loss_avoided,
        metadata={"source": "missed_trade_store"},
    )


def generate_labels(outcomes: Iterable[Mapping[str, Any]] = (), missed_trades: Iterable[Mapping[str, Any]] = ()) -> list[dict[str, Any]]:
    labels: list[TradeLabel] = []
    for row in outcomes:
        labels.append(label_from_outcome(row))
    for row in missed_trades:
        labels.append(label_from_missed_trade(row))
    return [label.to_dict() for label in labels]
