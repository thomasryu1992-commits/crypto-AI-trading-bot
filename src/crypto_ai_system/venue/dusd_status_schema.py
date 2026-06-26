from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Mapping


def _to_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        return float(value)
    except Exception:
        return default


@dataclass(frozen=True)
class DUSDStatus:
    enabled: bool
    peg_price: float
    peg_deviation_pct: float
    available_balance: float
    liquidity_status: str
    margin_mode: str | None = None
    healthy: bool = True
    block_reasons: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["block_reasons"] = list(self.block_reasons)
        return data


def evaluate_dusd_status(
    payload: Mapping[str, Any] | None = None,
    *,
    enabled: bool | None = None,
    max_peg_deviation_pct: float = 0.50,
    min_available_balance: float = 0.0,
) -> DUSDStatus:
    raw = dict(payload or {})
    is_enabled = bool(enabled if enabled is not None else raw.get("enabled", True))
    peg_price = _to_float(raw.get("peg_price") or raw.get("dusd_price") or raw.get("price"), 1.0)
    explicit_dev = raw.get("peg_deviation_pct") or raw.get("dusd_peg_deviation")
    peg_deviation_pct = abs(_to_float(explicit_dev, (peg_price - 1.0) * 100.0))
    balance = _to_float(raw.get("available_balance") or raw.get("dusd_available_balance"), 0.0)
    liquidity_status = str(raw.get("liquidity_status") or raw.get("dusd_liquidity_status") or "unknown").lower()
    margin_mode = raw.get("margin_mode") or raw.get("dusd_margin_mode")

    reasons: list[str] = []
    if not is_enabled:
        return DUSDStatus(False, peg_price, peg_deviation_pct, balance, liquidity_status, margin_mode, True, ())
    if peg_deviation_pct > max_peg_deviation_pct:
        reasons.append("DUSD_PEG_DEVIATION_TOO_HIGH")
    if liquidity_status in {"low", "insufficient", "unhealthy", "stale", "unknown"}:
        reasons.append("DUSD_LIQUIDITY_NOT_CONFIRMED")
    if balance < min_available_balance:
        reasons.append("DUSD_AVAILABLE_BALANCE_TOO_LOW")

    return DUSDStatus(
        enabled=is_enabled,
        peg_price=peg_price,
        peg_deviation_pct=peg_deviation_pct,
        available_balance=balance,
        liquidity_status=liquidity_status,
        margin_mode=str(margin_mode) if margin_mode is not None else None,
        healthy=not reasons,
        block_reasons=tuple(sorted(set(reasons))),
    )
