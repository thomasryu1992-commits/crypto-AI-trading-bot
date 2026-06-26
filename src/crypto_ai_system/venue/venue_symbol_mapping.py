from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Mapping

SUPPORTED_EXECUTION_VENUES = ("extended", "hyperliquid", "standx")


@dataclass(frozen=True)
class VenueSymbolMapping:
    canonical_symbol: str
    venue: str
    execution_symbol: str
    market_id: str
    base_asset: str
    quote_asset: str
    settlement_asset: str
    contract_type: str = "PERPETUAL"
    margin_asset: str | None = None
    notes: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class SymbolMappingTable:
    """Venue-aware canonical symbol mapping for the v4 execution foundation.

    The internal system uses a canonical symbol such as ``BTC-PERP``. Each
    execution venue can use a different market id, collateral token, or symbol
    form. This table keeps the mapping explicit so Price CSV / research symbols
    cannot accidentally become execution symbols.
    """

    def __init__(self, mappings: list[VenueSymbolMapping]) -> None:
        self._by_key = {(m.canonical_symbol.upper(), m.venue.lower()): m for m in mappings}

    def resolve(self, canonical_symbol: str, venue: str) -> VenueSymbolMapping:
        key = (str(canonical_symbol).upper(), str(venue).lower())
        if key not in self._by_key:
            raise KeyError(f"Unsupported symbol mapping: canonical_symbol={canonical_symbol}, venue={venue}")
        return self._by_key[key]

    def by_canonical(self, canonical_symbol: str) -> list[VenueSymbolMapping]:
        canonical = str(canonical_symbol).upper()
        return [m for (sym, _), m in sorted(self._by_key.items()) if sym == canonical]

    def to_dict(self) -> dict[str, list[dict[str, Any]]]:
        out: dict[str, list[dict[str, Any]]] = {}
        for (canonical, _venue), mapping in sorted(self._by_key.items()):
            out.setdefault(canonical, []).append(mapping.to_dict())
        return out


def build_default_symbol_mapping(extra: Mapping[str, Any] | None = None) -> SymbolMappingTable:
    mappings = [
        VenueSymbolMapping(
            canonical_symbol="BTC-PERP",
            venue="extended",
            execution_symbol="BTC-USD",
            market_id="BTC-USD",
            base_asset="BTC",
            quote_asset="USD",
            settlement_asset="USDC",
            margin_asset="USDC",
            notes="Extended primary candidate; live only after venue health and reconciliation gates.",
        ),
        VenueSymbolMapping(
            canonical_symbol="BTC-PERP",
            venue="hyperliquid",
            execution_symbol="BTC",
            market_id="BTC",
            base_asset="BTC",
            quote_asset="USD",
            settlement_asset="USDC",
            margin_asset="USDC",
            notes="Hyperliquid reference venue and secondary execution candidate.",
        ),
        VenueSymbolMapping(
            canonical_symbol="BTC-PERP",
            venue="standx",
            execution_symbol="BTC-USD",
            market_id="BTC-USD",
            base_asset="BTC",
            quote_asset="USD",
            settlement_asset="DUSD",
            margin_asset="DUSD",
            notes="StandX requires DUSD peg and liquidity risk gates.",
        ),
    ]

    # Optional config extension format:
    # {"BTC-PERP": {"venue": {"execution_symbol": "...", ...}}}
    for canonical, venue_map in dict(extra or {}).items():
        if not isinstance(venue_map, Mapping):
            continue
        for venue, raw in venue_map.items():
            if not isinstance(raw, Mapping):
                continue
            mappings.append(
                VenueSymbolMapping(
                    canonical_symbol=str(canonical).upper(),
                    venue=str(venue).lower(),
                    execution_symbol=str(raw.get("execution_symbol") or raw.get("market_id") or canonical),
                    market_id=str(raw.get("market_id") or raw.get("execution_symbol") or canonical),
                    base_asset=str(raw.get("base_asset") or str(canonical).split("-")[0]),
                    quote_asset=str(raw.get("quote_asset") or "USD"),
                    settlement_asset=str(raw.get("settlement_asset") or raw.get("margin_asset") or "USDC"),
                    contract_type=str(raw.get("contract_type") or "PERPETUAL"),
                    margin_asset=str(raw.get("margin_asset") or raw.get("settlement_asset") or "USDC"),
                    notes=str(raw.get("notes") or "configured mapping"),
                )
            )
    return SymbolMappingTable(mappings)


def resolve_venue_symbol(canonical_symbol: str = "BTC-PERP", venue: str = "extended") -> VenueSymbolMapping:
    return build_default_symbol_mapping().resolve(canonical_symbol, venue)
