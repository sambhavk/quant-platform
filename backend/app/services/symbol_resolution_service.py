"""Resolving a ticker the first time it is used (S-25.2 G-2).

The locked UI has no "add ticker" form: a symbol is typed into a plot or a
builder and the platform is expected to know it. So resolution is idempotent
and does the venue's work itself - normalise, validate against the venue's
rules, derive the vendor symbol - and only then asks the vendor whether the
ticker exists at all, because inserting a row for a typo would put a symbol in
the universe that can never be fetched.

The vendor probe is the one network call on a request path in the platform.
It is here rather than in a job because the screens need the symbol row back
before they can enqueue anything, and it is bounded: one short window, one
symbol. Everything that fetches bars in volume is still a job (R-12).
"""

from __future__ import annotations

from datetime import date, timedelta

from app.constants.market import SYMBOL_PROBE_DAYS
from app.domain.exchanges.exchange_registry import ExchangeRegistry
from app.domain.market.timeframe import Timeframe
from app.exceptions.price_download_error import PriceDownloadError
from app.exceptions.unknown_vendor_symbol_error import UnknownVendorSymbolError
from app.models.api.symbol_record import SymbolRecord
from app.models.api.symbol_resolve_request import SymbolResolveRequest
from app.repositories.price_source_registry import PriceSourceRegistry
from app.repositories.symbol_repository import SymbolRepository


class SymbolResolutionService:
    def __init__(
        self,
        symbol_repository: SymbolRepository,
        exchanges: ExchangeRegistry,
        price_sources: PriceSourceRegistry,
        default_exchange_key: str,
        default_vendor_key: str,
    ) -> None:
        self._symbol_repository = symbol_repository
        self._exchanges = exchanges
        self._price_sources = price_sources
        self._default_exchange_key = default_exchange_key
        self._default_vendor_key = default_vendor_key

    def resolve(self, request: SymbolResolveRequest, today: date) -> SymbolRecord:
        """A ticker already in the universe is returned untouched, vendor
        unasked: resolution runs on every first use of a symbol in a session,
        and re-probing a known ticker would put a network call behind every
        plot."""
        exchange = self._exchanges.get(request.exchange_key or self._default_exchange_key)
        vendor_key = request.vendor_key or self._default_vendor_key
        symbol = exchange.normalize_symbol(request.symbol)
        exchange.validate_symbol(symbol)
        existing = self._symbol_repository.find_by_symbol(exchange.key, symbol)
        if existing is not None:
            return existing
        vendor_symbol = exchange.to_vendor_symbol(symbol, vendor_key)
        self._assert_vendor_carries(vendor_key, vendor_symbol, today)
        return self._symbol_repository.create(
            SymbolRecord(
                symbol=symbol,
                vendor_symbol=vendor_symbol,
                exchange_key=exchange.key,
                vendor_key=vendor_key,
            )
        )

    def _assert_vendor_carries(self, vendor_key: str, vendor_symbol: str, today: date) -> None:
        """A recent window, not the full history: the question is whether the
        vendor knows the ticker, and a listed instrument has bars in the last
        few weeks. A long-delisted ticker fails here, which is correct - the
        platform cannot fetch it either.

        Two shapes mean the same thing. A ticker the vendor has never heard of
        comes back with no columns at all, which the adapter reports as a
        download failure; a ticker it knows but has no recent bars for comes
        back as an empty frame. Both are "cannot be fetched", and the universe
        must not gain a row either way.
        """
        try:
            probe = self._price_sources.get(vendor_key).fetch_bars(
                vendor_symbol,
                Timeframe.DAILY,
                today - timedelta(days=SYMBOL_PROBE_DAYS),
                today,
            )
        except PriceDownloadError as failure:
            raise UnknownVendorSymbolError(
                details={**self._probe_details(vendor_symbol, vendor_key), **failure.details}
            ) from failure
        if probe.empty:
            raise UnknownVendorSymbolError(details=self._probe_details(vendor_symbol, vendor_key))

    @staticmethod
    def _probe_details(vendor_symbol: str, vendor_key: str) -> dict[str, object]:
        return {
            "vendor_symbol": vendor_symbol,
            "vendor_key": vendor_key,
            "probe_days": SYMBOL_PROBE_DAYS,
        }
