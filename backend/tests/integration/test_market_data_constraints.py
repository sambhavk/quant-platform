"""One rejection case per CHECK, UNIQUE and foreign key of S-7.0 - S-7.3.
The database is the unit under test here, so nothing is mocked and no service
stands between the statement and the constraint."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.exc import DataError, IntegrityError

pytestmark = pytest.mark.integration

INSERT_SYMBOL = (
    "INSERT INTO symbols (symbol, vendor_symbol, exchange_id, instrument_kind) "
    "VALUES (:symbol, :vendor_symbol, :exchange_id, :instrument_kind)"
)
INSERT_BAR = (
    'INSERT INTO daily_bars (symbol_id, trade_date, "open", high, low, close, volume, '
    "exchange_id) VALUES (:symbol_id, :trade_date, :open, :high, :low, :close, :volume, "
    ":exchange_id)"
)
TRADE_DATE = date(2024, 1, 2)
UNSEEDED_DATE = date(2024, 1, 3)


@pytest.fixture
def seeded(migrated_engine: Engine) -> Iterator[dict[str, int]]:
    """One exchange, one symbol and one trading day, rolled back afterwards by
    the caller's own transaction."""
    with migrated_engine.begin() as connection:
        exchange_id = connection.execute(
            text("SELECT id FROM exchanges WHERE key = 'NSE'")
        ).scalar_one()
        connection.execute(
            text(
                "INSERT INTO trading_days (exchange_id, trade_date, source_symbol) "
                "VALUES (:exchange_id, :trade_date, '^NSEI') ON CONFLICT DO NOTHING"
            ),
            {"exchange_id": exchange_id, "trade_date": TRADE_DATE},
        )
        symbol_id = connection.execute(
            text(
                "INSERT INTO symbols (symbol, vendor_symbol, exchange_id) "
                "VALUES ('CONSTR', 'CONSTR.NS', :exchange_id) "
                "ON CONFLICT (exchange_id, symbol) DO UPDATE SET is_active = true RETURNING id"
            ),
            {"exchange_id": exchange_id},
        ).scalar_one()
    yield {"exchange_id": exchange_id, "symbol_id": symbol_id}
    with migrated_engine.begin() as connection:
        connection.execute(
            text("DELETE FROM daily_bars WHERE symbol_id = :symbol_id"), {"symbol_id": symbol_id}
        )
        connection.execute(text("DELETE FROM symbols WHERE id = :id"), {"id": symbol_id})
        connection.execute(
            text("DELETE FROM trading_days WHERE exchange_id = :id AND trade_date = :trade_date"),
            {"id": exchange_id, "trade_date": TRADE_DATE},
        )


def _execute(engine: Engine, statement: str, parameters: dict[str, object]) -> None:
    with engine.begin() as connection:
        connection.execute(text(statement), parameters)


# --- S-7.0 exchanges -------------------------------------------------------


def test_exchange_key_must_be_upper_case(migrated_engine: Engine) -> None:
    with pytest.raises(IntegrityError, match="exchanges_key_upper_check"):
        _execute(
            migrated_engine,
            "INSERT INTO exchanges (key, label, currency_code, timezone_name, "
            "trading_days_per_year) VALUES ('bse', 'Bombay', 'INR', 'Asia/Kolkata', 250)",
            {},
        )


def test_exchange_key_is_unique(migrated_engine: Engine) -> None:
    with pytest.raises(IntegrityError, match="exchanges_key_key"):
        _execute(
            migrated_engine,
            "INSERT INTO exchanges (key, label, currency_code, timezone_name, "
            "trading_days_per_year) VALUES ('NSE', 'Duplicate', 'INR', 'Asia/Kolkata', 252)",
            {},
        )


def test_exchange_trading_days_per_year_has_bounds(migrated_engine: Engine) -> None:
    with pytest.raises(IntegrityError, match="trading_days_per_year_range"):
        _execute(
            migrated_engine,
            "INSERT INTO exchanges (key, label, currency_code, timezone_name, "
            "trading_days_per_year) VALUES ('XXX', 'Too many', 'INR', 'Asia/Kolkata', 400)",
            {},
        )


def test_exchange_currency_code_is_three_characters(migrated_engine: Engine) -> None:
    with pytest.raises(DataError):
        _execute(
            migrated_engine,
            "INSERT INTO exchanges (key, label, currency_code, timezone_name, "
            "trading_days_per_year) VALUES ('YYY', 'Wide', 'RUPEE', 'Asia/Kolkata', 252)",
            {},
        )


# --- S-7.1 symbols ---------------------------------------------------------


def test_symbol_must_be_upper_case(migrated_engine: Engine, seeded: dict[str, int]) -> None:
    with pytest.raises(IntegrityError, match="symbols_symbol_upper_check"):
        _execute(
            migrated_engine,
            INSERT_SYMBOL,
            {
                "symbol": "reliance",
                "vendor_symbol": "RELIANCE.NS",
                "exchange_id": seeded["exchange_id"],
                "instrument_kind": "equity",
            },
        )


def test_symbol_instrument_kind_is_a_closed_domain(
    migrated_engine: Engine, seeded: dict[str, int]
) -> None:
    with pytest.raises(IntegrityError, match="symbols_instrument_kind_check"):
        _execute(
            migrated_engine,
            INSERT_SYMBOL,
            {
                "symbol": "FUTURE",
                "vendor_symbol": "FUTURE.NS",
                "exchange_id": seeded["exchange_id"],
                "instrument_kind": "derivative",
            },
        )


def test_symbol_is_unique_per_exchange(migrated_engine: Engine, seeded: dict[str, int]) -> None:
    with pytest.raises(IntegrityError, match="symbols_exchange_id_symbol_key"):
        _execute(
            migrated_engine,
            INSERT_SYMBOL,
            {
                "symbol": "CONSTR",
                "vendor_symbol": "CONSTR2.NS",
                "exchange_id": seeded["exchange_id"],
                "instrument_kind": "equity",
            },
        )


def test_vendor_symbol_is_unique_per_vendor(
    migrated_engine: Engine, seeded: dict[str, int]
) -> None:
    with pytest.raises(IntegrityError, match="symbols_vendor_key_vendor_symbol_key"):
        _execute(
            migrated_engine,
            INSERT_SYMBOL,
            {
                "symbol": "CONSTR2",
                "vendor_symbol": "CONSTR.NS",
                "exchange_id": seeded["exchange_id"],
                "instrument_kind": "equity",
            },
        )


def test_symbol_needs_an_existing_exchange(migrated_engine: Engine) -> None:
    with pytest.raises(IntegrityError, match="symbols_exchange_id_fkey"):
        _execute(
            migrated_engine,
            INSERT_SYMBOL,
            {
                "symbol": "ORPHAN",
                "vendor_symbol": "ORPHAN.NS",
                "exchange_id": 9_999_999,
                "instrument_kind": "equity",
            },
        )


# --- S-7.2 trading_days ----------------------------------------------------


def test_trading_day_is_unique_per_exchange(
    migrated_engine: Engine, seeded: dict[str, int]
) -> None:
    with pytest.raises(IntegrityError, match="trading_days_pkey"):
        _execute(
            migrated_engine,
            "INSERT INTO trading_days (exchange_id, trade_date, source_symbol) "
            "VALUES (:exchange_id, :trade_date, '^NSEI')",
            {"exchange_id": seeded["exchange_id"], "trade_date": TRADE_DATE},
        )


def test_trading_day_needs_an_existing_exchange(migrated_engine: Engine) -> None:
    with pytest.raises(IntegrityError, match="trading_days_exchange_id_fkey"):
        _execute(
            migrated_engine,
            "INSERT INTO trading_days (exchange_id, trade_date, source_symbol) "
            "VALUES (9999999, :trade_date, '^NSEI')",
            {"trade_date": TRADE_DATE},
        )


# --- S-7.3 daily_bars ------------------------------------------------------


def _bar(seeded: dict[str, int], **overrides: object) -> dict[str, object]:
    row: dict[str, object] = {
        "symbol_id": seeded["symbol_id"],
        "trade_date": TRADE_DATE,
        "open": 100,
        "high": 110,
        "low": 90,
        "close": 105,
        "volume": 1000,
        "exchange_id": seeded["exchange_id"],
    }
    row.update(overrides)
    return row


def test_bar_high_cannot_be_below_low(migrated_engine: Engine, seeded: dict[str, int]) -> None:
    with pytest.raises(IntegrityError, match="daily_bars_high_at_least_low_check"):
        _execute(migrated_engine, INSERT_BAR, _bar(seeded, high=80, low=90))


def test_bar_prices_must_be_positive(migrated_engine: Engine, seeded: dict[str, int]) -> None:
    with pytest.raises(IntegrityError, match="daily_bars_prices_positive_check"):
        _execute(migrated_engine, INSERT_BAR, _bar(seeded, open=0))


def test_bar_volume_cannot_be_negative(migrated_engine: Engine, seeded: dict[str, int]) -> None:
    with pytest.raises(IntegrityError, match="daily_bars_volume_non_negative_check"):
        _execute(migrated_engine, INSERT_BAR, _bar(seeded, volume=-1))


def test_bar_must_fall_on_a_stored_trading_day(
    migrated_engine: Engine, seeded: dict[str, int]
) -> None:
    """The calendar alignment of R-3 is a foreign key, not a service
    assertion, so a direct insert cannot bypass it."""
    with pytest.raises(IntegrityError, match="daily_bars_exchange_id_trade_date_fkey"):
        _execute(migrated_engine, INSERT_BAR, _bar(seeded, trade_date=UNSEEDED_DATE))


def test_bar_needs_an_existing_symbol(migrated_engine: Engine, seeded: dict[str, int]) -> None:
    with pytest.raises(IntegrityError, match="daily_bars_symbol_id_fkey"):
        _execute(migrated_engine, INSERT_BAR, _bar(seeded, symbol_id=9_999_999))


def test_bar_is_unique_per_symbol_and_date(migrated_engine: Engine, seeded: dict[str, int]) -> None:
    _execute(migrated_engine, INSERT_BAR, _bar(seeded))
    try:
        with pytest.raises(IntegrityError, match="daily_bars_pkey"):
            _execute(migrated_engine, INSERT_BAR, _bar(seeded, close=106))
    finally:
        _execute(
            migrated_engine,
            "DELETE FROM daily_bars WHERE symbol_id = :symbol_id",
            {"symbol_id": seeded["symbol_id"]},
        )
