"""The single place that knows anything venue-specific (S-6.0). Nothing in
services, repositories, routers or the rest of domain reads a venue constant
directly: every one of them receives the resolved adapter."""

from __future__ import annotations

from abc import ABC, abstractmethod

from app.domain.market.timeframe import Timeframe


class ExchangeAdapter(ABC):
    @property
    @abstractmethod
    def key(self) -> str: ...

    @property
    @abstractmethod
    def label(self) -> str: ...

    @property
    @abstractmethod
    def currency_code(self) -> str: ...

    @property
    @abstractmethod
    def timezone_name(self) -> str: ...

    @property
    @abstractmethod
    def trading_days_per_year(self) -> int: ...

    @property
    @abstractmethod
    def calendar_source_symbol(self) -> str:
        """The instrument whose bar dates define the session calendar (A-3)."""

    @property
    @abstractmethod
    def benchmark_symbol(self) -> str: ...

    @property
    @abstractmethod
    def supported_timeframes(self) -> tuple[Timeframe, ...]: ...

    @property
    @abstractmethod
    def default_cost_model_key(self) -> str: ...

    @property
    @abstractmethod
    def allows_delivery_short(self) -> bool: ...

    @abstractmethod
    def normalize_symbol(self, raw_symbol: str) -> str: ...

    @abstractmethod
    def to_vendor_symbol(self, symbol: str, vendor_key: str) -> str: ...

    @abstractmethod
    def validate_symbol(self, symbol: str) -> None:
        """Raises InvalidSymbolFormatError when the symbol is not well formed."""
