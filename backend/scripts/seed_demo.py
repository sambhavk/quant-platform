"""What `make seed` runs (S-11.0): sync the calendar and one symbol over a
short range so a fresh clone has something to backtest.

It goes through the same services the API uses, built by the same composition
root, and never through raw SQL, so seeding cannot drift from ingestion. Both
steps are idempotent - the calendar insert ignores a session it already holds
and the bar upsert writes only where a value differs - so a second run inserts
nothing.

It calls out to the live price vendor, so the symbol and the range are arguments
with defaults rather than a hardcoded fixture.
"""

from __future__ import annotations

import argparse
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.config.database import get_session_factory
from app.config.settings import Settings, get_settings
from app.dependencies import Dependencies, build_dependencies
from app.domain.exchanges.exchange_adapter import ExchangeAdapter
from app.models.orm.daily_bar import DailyBar
from app.models.orm.exchange import Exchange
from app.models.orm.symbol import Symbol

DEFAULT_SYMBOL = "RELIANCE"
# The range is a year and a half rather than the six months a backtest needs,
# because an indicator's warmup is trimmed from the front of whatever it reads
# (S-6.5): a seed that started on the window's own first session would leave a
# fresh clone unable to run the very backtest it was seeded for.
DEFAULT_START_DATE = date(2022, 1, 3)
DEFAULT_END_DATE = date(2023, 6, 30)

SYMBOL_ARGUMENT = "--symbol"
START_ARGUMENT = "--start"
END_ARGUMENT = "--end"
ONLY_WHEN_EMPTY_ARGUMENT = "--only-when-empty"
SYMBOL_HELP = "Exchange symbol to ingest"
START_HELP = "First calendar date of the range (YYYY-MM-DD)"
END_HELP = "Last calendar date of the range (YYYY-MM-DD)"
ONLY_WHEN_EMPTY_HELP = "Do nothing if any daily bar is already stored"
ONLY_WHEN_EMPTY_DESTINATION = "only_when_empty"

CALENDAR_MESSAGE = "calendar: {days} trading day(s) inserted for {start} to {end}"
SYMBOL_CREATED_MESSAGE = "symbol: {symbol} created as id {symbol_id} ({vendor_symbol})"
SYMBOL_PRESENT_MESSAGE = "symbol: {symbol} already present as id {symbol_id}"
BARS_MESSAGE = (
    "bars for {symbol}: {inserted} inserted, {updated} updated, covering {first} to {last}, "
    "{missing} trading day(s) with no vendor row"
)
DONE_MESSAGE = "seed complete; a second run inserts nothing."
ALREADY_SEEDED_MESSAGE = "nothing to seed: daily_bars already holds rows."


class SilentProgress:
    """A seed run prints a summary rather than a progress stream, and nothing
    cancels it, so the progress seam is satisfied and left silent."""

    def report(self, fraction: float) -> None:
        """Deliberately empty: there is no job row to report against."""

    def raise_if_cancelled(self) -> None:
        """Deliberately empty: a script run has no cancellation flag."""


def parse_arguments(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(SYMBOL_ARGUMENT, default=DEFAULT_SYMBOL, help=SYMBOL_HELP)
    parser.add_argument(
        START_ARGUMENT, type=date.fromisoformat, default=DEFAULT_START_DATE, help=START_HELP
    )
    parser.add_argument(
        END_ARGUMENT, type=date.fromisoformat, default=DEFAULT_END_DATE, help=END_HELP
    )
    parser.add_argument(
        ONLY_WHEN_EMPTY_ARGUMENT,
        action="store_true",
        dest=ONLY_WHEN_EMPTY_DESTINATION,
        help=ONLY_WHEN_EMPTY_HELP,
    )
    return parser.parse_args(argv)


def is_any_bar_stored(session_factory: sessionmaker[Session]) -> bool:
    """Whether this database has been seeded, asked of the one table a seed
    always writes. `make up` seeds only an empty database: the seed reaches the
    live price vendor, so the guard has to be a row count rather than the
    upsert's own idempotence, and it belongs here with the rest of the data
    access rather than in a `psql` call inside the start script."""
    with session_factory() as session:
        return session.scalars(select(DailyBar.symbol_id).limit(1)).first() is not None


def ensure_symbol(
    session_factory: sessionmaker[Session],
    exchange: ExchangeAdapter,
    raw_symbol: str,
    vendor_key: str,
) -> tuple[int, bool]:
    """Returns the symbol's id and whether this run created it. The symbol is
    normalized and validated by the exchange adapter, exactly as the create
    endpoint does, so a seed run cannot store a symbol the API would reject."""
    symbol = exchange.normalize_symbol(raw_symbol)
    exchange.validate_symbol(symbol)
    with session_factory() as session:
        exchange_id = session.scalars(select(Exchange.id).where(Exchange.key == exchange.key)).one()
        existing = session.scalars(
            select(Symbol).where(Symbol.exchange_id == exchange_id, Symbol.symbol == symbol)
        ).first()
        if existing is not None:
            return existing.id, False
        row = Symbol(
            symbol=symbol,
            vendor_symbol=exchange.to_vendor_symbol(symbol, vendor_key),
            exchange_id=exchange_id,
            vendor_key=vendor_key,
        )
        session.add(row)
        session.commit()
        return row.id, True


def ingest_symbol(
    dependencies: Dependencies, raw_symbol: str, start_date: date, end_date: date
) -> None:
    """One symbol's row and its bars. The benchmark goes through this too: it
    is an ordinary symbol to everything below the exchange adapter, and the
    adapter is what knows an index symbol from an equity one."""
    symbol_id, was_created = ensure_symbol(
        dependencies.session_factory,
        dependencies.exchange,
        raw_symbol,
        dependencies.settings.default_vendor_key,
    )
    if was_created:
        vendor_symbol = dependencies.exchange.to_vendor_symbol(
            dependencies.exchange.normalize_symbol(raw_symbol),
            dependencies.settings.default_vendor_key,
        )
        print(
            SYMBOL_CREATED_MESSAGE.format(
                symbol=raw_symbol, symbol_id=symbol_id, vendor_symbol=vendor_symbol
            )
        )
    else:
        print(SYMBOL_PRESENT_MESSAGE.format(symbol=raw_symbol, symbol_id=symbol_id))

    result = dependencies.market_data_sync_service.sync_symbol(
        symbol_id, start_date, end_date, SilentProgress()
    )
    print(
        BARS_MESSAGE.format(
            symbol=raw_symbol,
            inserted=result.bars_inserted,
            updated=result.bars_updated,
            first=result.first_date,
            last=result.last_date,
            missing=result.missing_trading_days,
        )
    )


def seed(dependencies: Dependencies, raw_symbol: str, start_date: date, end_date: date) -> None:
    """The benchmark is seeded alongside the symbol, not as a convenience: every
    backtest values a `^NSEI` buy-and-hold over the run's own sessions (Q-3), so
    a clone seeded without it has bars it cannot backtest.
    """
    trading_days = dependencies.calendar_service.sync_calendar(start_date, end_date)
    print(CALENDAR_MESSAGE.format(days=trading_days, start=start_date, end=end_date))

    for symbol in dict.fromkeys((raw_symbol, dependencies.exchange.benchmark_symbol)):
        ingest_symbol(dependencies, symbol, start_date, end_date)
    print(DONE_MESSAGE)


def main(argv: list[str] | None = None) -> None:
    arguments = parse_arguments(argv)
    settings: Settings = get_settings()
    dependencies = build_dependencies(settings, get_session_factory())
    if arguments.only_when_empty and is_any_bar_stored(dependencies.session_factory):
        print(ALREADY_SEEDED_MESSAGE)
        return
    seed(dependencies, arguments.symbol, arguments.start, arguments.end)


if __name__ == "__main__":
    main()
