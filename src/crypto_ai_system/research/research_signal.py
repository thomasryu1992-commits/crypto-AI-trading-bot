from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class ResearchSignal:
    signal_id: str
    timestamp: str
    symbol: str
    timeframe: str
    exchange_market: str

    data_source: str
    data_source_role: str
    data_quality_status: str
    data_freshness_sec: float | None
    trading_allowed_by_data_source: bool

    close: float | None
    score_total: float
    score_bias: str
    market_regime: str
    market_condition: str
    mtf_bias: str
    mtf_alignment_score: float

    preferred_venue: str | None = None
    backup_venue: str | None = None
    venue_rank: list[dict[str, Any]] = field(default_factory=list)
    venue_health_score: float = 0.0
    exchange_execution_score: float = 0.0
    venue_block_reasons: dict[str, list[str]] = field(default_factory=dict)
    venue_execution_allowed: bool = True

    entry_side: str = 'FLAT'
    entry_allowed: bool = False
    entry_confidence: float = 0.0
    block_reasons: list[str] = field(default_factory=list)

    score_components: dict[str, Any] = field(default_factory=dict)
    features: dict[str, Any] = field(default_factory=dict)
    trade_permission: dict[str, Any] = field(default_factory=dict)
    price_context: dict[str, Any] = field(default_factory=dict)
    scenarios: dict[str, Any] = field(default_factory=dict)
    snapshot: dict[str, Any] = field(default_factory=dict)
    version: str = 'research_signal_v2_step169_venue_extension'

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
