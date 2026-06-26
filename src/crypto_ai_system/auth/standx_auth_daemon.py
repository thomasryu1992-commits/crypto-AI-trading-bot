from __future__ import annotations

import hashlib
from dataclasses import asdict, dataclass, field
from datetime import timedelta
from typing import Any, Callable, Mapping

from .standx_token_cache import StandXTokenCache, utc_now, utc_now_iso


@dataclass
class StandXAuthDaemonResult:
    status: str
    enabled: bool
    refreshed: bool
    token_cache_status: dict[str, Any]
    daemon_allowed_to_refresh: bool
    block_reasons: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    live_order_executed: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class StandXAuthDaemon:
    """Background-style token refresh owner for StandX.

    This class is deliberately separate from StandXAdapter. In production this
    can be scheduled or run in a background process. Step175 keeps it offline and
    deterministic by accepting an optional token_provider callable.
    """

    def __init__(self, cache: StandXTokenCache | None = None, cfg: Mapping[str, Any] | None = None, token_provider: Callable[[], Mapping[str, Any]] | None = None) -> None:
        self.cache = cache or StandXTokenCache()
        self.cfg = dict(cfg or {})
        self.token_provider = token_provider

    def refresh_if_needed(self) -> StandXAuthDaemonResult:
        enabled = bool(self.cfg.get("enabled", False))
        min_ttl = float(self.cfg.get("min_token_ttl_sec_for_order", 60))
        ratio = float(self.cfg.get("refresh_before_expiry_ratio", 0.75))
        if not enabled:
            return StandXAuthDaemonResult(
                status="AUTH_DAEMON_DISABLED",
                enabled=False,
                refreshed=False,
                token_cache_status=self.cache.status(min_ttl_sec_for_order=min_ttl).to_dict(),
                daemon_allowed_to_refresh=False,
                warnings=["STANDX_AUTH_DAEMON_DISABLED"],
            )
        status = self.cache.status(min_ttl_sec_for_order=min_ttl)
        should_refresh = (not status.usable_for_order) or (status.ttl_sec < max(min_ttl, min_ttl / max(0.01, 1.0 - ratio)))
        if not should_refresh:
            return StandXAuthDaemonResult(
                status="AUTH_TOKEN_STILL_VALID",
                enabled=True,
                refreshed=False,
                token_cache_status=status.to_dict(),
                daemon_allowed_to_refresh=True,
                warnings=list(status.warnings),
            )
        try:
            token_data = dict(self.token_provider() if self.token_provider else self._deterministic_demo_provider())
            token = str(token_data.get("token") or token_data.get("access_token") or token_data.get("jwt") or "")
            expires_at = token_data.get("expires_at") or token_data.get("expiry")
            if not token or not expires_at:
                raise ValueError("token_provider_missing_token_or_expiry")
            self.cache.set_token(token, expires_at, refreshed_at=utc_now())
            return StandXAuthDaemonResult(
                status="AUTH_TOKEN_REFRESHED",
                enabled=True,
                refreshed=True,
                token_cache_status=self.cache.status(min_ttl_sec_for_order=min_ttl).to_dict(),
                daemon_allowed_to_refresh=True,
            )
        except Exception as exc:
            return StandXAuthDaemonResult(
                status="AUTH_REFRESH_FAILED",
                enabled=True,
                refreshed=False,
                token_cache_status=self.cache.status(min_ttl_sec_for_order=min_ttl).to_dict(),
                daemon_allowed_to_refresh=True,
                block_reasons=["STANDX_AUTH_REFRESH_FAILED"],
                warnings=[str(exc)],
            )

    def _deterministic_demo_provider(self) -> dict[str, Any]:
        seed = f"standx|{utc_now_iso()}".encode("utf-8")
        return {
            "token": "standx_demo_" + hashlib.sha1(seed).hexdigest()[:24],
            "expires_at": (utc_now() + timedelta(minutes=30)).isoformat(),
        }
