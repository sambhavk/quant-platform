"""S-6.0: the adapter is the only place a venue fact lives, so these cases
pin every property the rest of the platform reads through it."""

from __future__ import annotations

import pytest

from app.domain.exchanges.exchange_registry import ExchangeRegistry
from app.domain.exchanges.exchange_settings import ExchangeSettings
from app.domain.exchanges.nse_exchange_adapter import NseExchangeAdapter
from app.domain.market.timeframe import Timeframe
from app.exceptions.invalid_symbol_format_error import InvalidSymbolFormatError
from app.exceptions.unknown_exchange_error import UnknownExchangeError
from app.exceptions.unsupported_vendor_error import UnsupportedVendorError

CALENDAR_SYMBOL = "^NSEI"
TRADING_DAYS_PER_YEAR = 252


@pytest.fixture
def adapter() -> NseExchangeAdapter:
    return NseExchangeAdapter(
        ExchangeSettings(
            calendar_source_symbol=CALENDAR_SYMBOL,
            benchmark_symbol=CALENDAR_SYMBOL,
            trading_days_per_year=TRADING_DAYS_PER_YEAR,
        )
    )


def test_venue_facts_are_read_from_the_adapter(adapter: NseExchangeAdapter) -> None:
    assert adapter.key == "NSE"
    assert adapter.currency_code == "INR"
    assert adapter.timezone_name == "Asia/Kolkata"
    assert adapter.trading_days_per_year == TRADING_DAYS_PER_YEAR
    assert adapter.calendar_source_symbol == CALENDAR_SYMBOL
    assert adapter.benchmark_symbol == CALENDAR_SYMBOL
    assert adapter.supported_timeframes == (Timeframe.DAILY,)
    assert adapter.default_cost_model_key == "india_equity"
    assert adapter.allows_delivery_short is False


def test_annualization_reads_the_adapter_not_a_constant(adapter: NseExchangeAdapter) -> None:
    assert Timeframe.DAILY.bars_per_year(adapter) == TRADING_DAYS_PER_YEAR


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("  reliance ", "RELIANCE"), ("m&m", "M&M"), ("bajaj-auto", "BAJAJ-AUTO")],
)
def test_normalize_symbol_upper_cases_and_strips(
    adapter: NseExchangeAdapter, raw: str, expected: str
) -> None:
    assert adapter.normalize_symbol(raw) == expected


def test_vendor_symbol_appends_the_suffix_for_an_equity(adapter: NseExchangeAdapter) -> None:
    assert adapter.to_vendor_symbol("reliance", "yfinance") == "RELIANCE.NS"


def test_vendor_symbol_leaves_an_index_alone(adapter: NseExchangeAdapter) -> None:
    """The calendar and benchmark instrument is an index, which carries no
    .NS suffix at the vendor."""
    assert adapter.to_vendor_symbol(CALENDAR_SYMBOL, "yfinance") == CALENDAR_SYMBOL


def test_vendor_symbol_rejects_an_unknown_vendor(adapter: NseExchangeAdapter) -> None:
    with pytest.raises(UnsupportedVendorError) as raised:
        adapter.to_vendor_symbol("RELIANCE", "bloomberg")
    assert raised.value.error_code == "ERR_UNSUPPORTED_VENDOR"


@pytest.mark.parametrize("symbol", ["RELIANCE", "M&M", "BAJAJ-AUTO", "^NSEI", "TCS"])
def test_valid_symbols_are_accepted(adapter: NseExchangeAdapter, symbol: str) -> None:
    adapter.validate_symbol(symbol)


@pytest.mark.parametrize("symbol", ["", "RELIANCE INDUSTRIES", "A" * 21, "REL!ANCE", "-LEADING"])
def test_malformed_symbols_are_rejected(adapter: NseExchangeAdapter, symbol: str) -> None:
    with pytest.raises(InvalidSymbolFormatError) as raised:
        adapter.validate_symbol(symbol)
    assert raised.value.error_code == "ERR_INVALID_SYMBOL_FORMAT"
    assert raised.value.http_status == 422


def test_registry_returns_the_registered_adapter(adapter: NseExchangeAdapter) -> None:
    registry = ExchangeRegistry()
    registry.register(adapter)
    assert registry.get("NSE") is adapter
    assert registry.all() == (adapter,)


def test_registry_raises_a_typed_error_for_an_unknown_key() -> None:
    """A key is a dictionary lookup, never a module path, so a crafted key is
    a 404 rather than an import (S-14)."""
    registry = ExchangeRegistry()
    with pytest.raises(UnknownExchangeError) as raised:
        registry.get("../../etc/passwd")
    assert raised.value.http_status == 404
