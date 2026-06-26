from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Mapping


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def utc_now_iso() -> str:
    return utc_now().isoformat()


def parse_expiry(value: Any) -> datetime | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    try:
        text = str(value).replace("Z", "+00:00")
        dt = datetime.fromisoformat(text)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        return None


@dataclass
class StandXTokenStatus:
    token_present: bool
    status: str
    expires_at: str | None
    ttl_sec: float
    min_ttl_sec_for_order: float
    usable_for_order: bool
    block_reasons: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    last_refresh_at: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class StandXTokenCache:
    """In-memory read/write token cache for the StandX AuthDaemon.

    Adapters must treat this cache as read-only. Only StandXAuthDaemon should
    call set_token() or clear().
    """

    def __init__(self, token: str | None = None, expires_at: Any = None, *, last_refresh_at: Any = None) -> None:
        self._token = token
        self._expires_at = parse_expiry(expires_at)
        self._last_refresh_at = parse_expiry(last_refresh_at)

    @classmethod
    def from_snapshot(cls, snapshot: Mapping[str, Any] | None) -> "StandXTokenCache":
        data = dict(snapshot or {})
        auth = data.get("standx_auth") if isinstance(data.get("standx_auth"), Mapping) else data
        return cls(
            token=auth.get("token") or auth.get("access_token") or auth.get("jwt"),
            expires_at=auth.get("expires_at") or auth.get("expiry") or auth.get("token_expiry"),
            last_refresh_at=auth.get("last_refresh_at"),
        )

    def set_token(self, token: str, expires_at: Any, *, refreshed_at: Any = None) -> None:
        self._token = str(token or "") or None
        self._expires_at = parse_expiry(expires_at)
        self._last_refresh_at = parse_expiry(refreshed_at) or utc_now()

    def clear(self) -> None:
        self._token = None
        self._expires_at = None
        self._last_refresh_at = None

    def get_token(self) -> str | None:
        return self._token

    def expires_at(self) -> datetime | None:
        return self._expires_at

    def ttl_sec(self, *, now: datetime | None = None) -> float:
        if not self._expires_at:
            return 0.0
        now = now or utc_now()
        return max(0.0, (self._expires_at - now).total_seconds())

    def status(self, *, min_ttl_sec_for_order: float = 60.0) -> StandXTokenStatus:
        ttl = self.ttl_sec()
        present = bool(self._token)
        reasons: list[str] = []
        warnings: list[str] = []
        if not present:
            reasons.append("STANDX_TOKEN_MISSING")
        if present and self._expires_at is None:
            reasons.append("STANDX_TOKEN_EXPIRY_MISSING")
        if present and self._expires_at is not None and ttl <= 0:
            reasons.append("STANDX_TOKEN_EXPIRED")
        if present and self._expires_at is not None and 0 < ttl < float(min_ttl_sec_for_order):
            reasons.append("STANDX_TOKEN_TTL_TOO_LOW")
        usable = present and not reasons
        status = "USABLE" if usable else "BLOCKED"
        if present and self._expires_at is not None and ttl < float(min_ttl_sec_for_order) * 2 and ttl >= float(min_ttl_sec_for_order):
            warnings.append("STANDX_TOKEN_NEAR_REFRESH_WINDOW")
        return StandXTokenStatus(
            token_present=present,
            status=status,
            expires_at=self._expires_at.isoformat() if self._expires_at else None,
            ttl_sec=round(ttl, 6),
            min_ttl_sec_for_order=float(min_ttl_sec_for_order),
            usable_for_order=usable,
            block_reasons=reasons,
            warnings=warnings,
            last_refresh_at=self._last_refresh_at.isoformat() if self._last_refresh_at else None,
        )

    def snapshot(self, *, min_ttl_sec_for_order: float = 60.0, include_token: bool = False) -> dict[str, Any]:
        out = self.status(min_ttl_sec_for_order=min_ttl_sec_for_order).to_dict()
        out["token"] = self._token if include_token else ("***" if self._token else None)
        return out


def demo_valid_cache(ttl_sec: int = 3600) -> StandXTokenCache:
    cache = StandXTokenCache()
    cache.set_token("demo_standx_jwt", utc_now() + timedelta(seconds=ttl_sec))
    return cache
