"""NSE cash equities (S-6.0). The only module in app/domain that may read
app/constants/exchanges/nse.py."""

from __future__ import annotations

import re

from app.constants.exchanges.nse import (
    NSE_CURRENCY_CODE,
    NSE_INDEX_SYMBOL_PATTERN,
    NSE_KEY,
    NSE_LABEL,
    NSE_SYMBOL_PATTERN,
    NSE_TIMEZONE_NAME,
    NSE_VENDOR_SYMBOL_SUFFIX,
)
from app.constants.market import VENDOR_KEY_YFINANCE
from app.constants.simulation import COST_MODEL_KEY_INDIA_EQUITY
from app.domain.exchanges.exchange_adapter import ExchangeAdapter
from app.domain.exchanges.exchange_settings import ExchangeSettings
from app.domain.market.timeframe import Timeframe
from app.exceptions.invalid_symbol_format_error import InvalidSymbolFormatError
from app.exceptions.unsupported_vendor_error import UnsupportedVendorError

_EQUITY_SYMBOL = re.compile(NSE_SYMBOL_PATTERN)
_INDEX_SYMBOL = re.compile(NSE_INDEX_SYMBOL_PATTERN)


class NseExchangeAdapter(ExchangeAdapter):
    """Delivery equities only, so shorting is not permitted (A-6)."""

    def __init__(self, settings: ExchangeSettings) -> None:
        self._settings = settings

    @property
    def key(self) -> str:
        return NSE_KEY

    @property
    def label(self) -> str:
        return NSE_LABEL

    @property
    def currency_code(self) -> str:
        return NSE_CURRENCY_CODE

    @property
    def timezone_name(self) -> str:
        return NSE_TIMEZONE_NAME

    @property
    def trading_days_per_year(self) -> int:
        return self._settings.trading_days_per_year

    @property
    def calendar_source_symbol(self) -> str:
        return self._settings.calendar_source_symbol

    @property
    def benchmark_symbol(self) -> str:
        return self._settings.benchmark_symbol

    @property
    def supported_timeframes(self) -> tuple[Timeframe, ...]:
        return (Timeframe.DAILY,)

    @property
    def default_cost_model_key(self) -> str:
        return COST_MODEL_KEY_INDIA_EQUITY

    @property
    def allows_delivery_short(self) -> bool:
        return False

    def normalize_symbol(self, raw_symbol: str) -> str:
        return raw_symbol.strip().upper()

    def to_vendor_symbol(self, symbol: str, vendor_key: str) -> str:
        if vendor_key != VENDOR_KEY_YFINANCE:
            raise UnsupportedVendorError(details={"vendor_key": vendor_key, "exchange": self.key})
        normalized = self.normalize_symbol(symbol)
        if _INDEX_SYMBOL.fullmatch(normalized):
            return normalized
        return f"{normalized}{NSE_VENDOR_SYMBOL_SUFFIX}"

    def validate_symbol(self, symbol: str) -> None:
        normalized = self.normalize_symbol(symbol)
        if _EQUITY_SYMBOL.fullmatch(normalized) or _INDEX_SYMBOL.fullmatch(normalized):
            return
        raise InvalidSymbolFormatError(details={"symbol": symbol, "exchange": self.key})
