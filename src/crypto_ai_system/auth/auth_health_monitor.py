from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Mapping

from .standx_token_cache import StandXTokenCache


@dataclass(frozen=True)
class AuthHealthStatus:
    venue: str
    healthy: bool
    status: str
    block_reasons: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def evaluate_standx_auth_health(snapshot: Mapping[str, Any] | None = None, *, cfg: Mapping[str, Any] | None = None, mode: str = "paper") -> AuthHealthStatus:
    data = dict(snapshot or {})
    cfg = dict(cfg or {})
    enabled = bool(cfg.get("enabled", False))
    min_ttl = float(cfg.get("min_token_ttl_sec_for_order", 60))
    requires_auth = bool(data.get("requires_standx_auth_daemon") or data.get("requires_auth") or enabled)
    if str(mode or "paper").lower() in {"paper", "paper_forward"} and not requires_auth:
        return AuthHealthStatus(venue="standx", healthy=True, status="AUTH_NOT_REQUIRED_FOR_PAPER", warnings=["STANDX_AUTH_DAEMON_NOT_REQUIRED_IN_PAPER_MODE"])
    if not requires_auth:
        return AuthHealthStatus(venue="standx", healthy=True, status="AUTH_NOT_REQUIRED")
    cache = StandXTokenCache.from_snapshot(data)
    status = cache.status(min_ttl_sec_for_order=min_ttl)
    healthy = bool(status.usable_for_order)
    return AuthHealthStatus(
        venue="standx",
        healthy=healthy,
        status="AUTH_HEALTHY" if healthy else "AUTH_BLOCKED",
        block_reasons=list(status.block_reasons),
        warnings=list(status.warnings),
        details=status.to_dict(),
    )
