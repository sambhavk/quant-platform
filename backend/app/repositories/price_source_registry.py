"""PriceSourceRegistry (S-24.2). MarketDataSyncService resolves the vendor
from the symbol row, so a CSV importer or a broker feed is one new file."""

from __future__ import annotations

from app.exceptions.unknown_vendor_error import UnknownVendorError
from app.repositories.price_source_repository import PriceSourceRepository


class PriceSourceRegistry:
    def __init__(self) -> None:
        self._sources: dict[str, PriceSourceRepository] = {}

    def register(self, repository: PriceSourceRepository) -> None:
        self._sources[repository.vendor_key] = repository

    def get(self, vendor_key: str) -> PriceSourceRepository:
        try:
            return self._sources[vendor_key]
        except KeyError:
            raise UnknownVendorError(details={"vendor_key": vendor_key}) from None

    def all(self) -> tuple[PriceSourceRepository, ...]:
        return tuple(self._sources.values())
