"""S-6.3 and S-6.4 against a real Postgres. The price source is the only fake;
every row below is read back out of the database it was written to."""

from __future__ import annotations

from datetime import date, timedelta

import pandas as pd
import pytest
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.constants.market import MAX_LISTING_LAG_ROWS
from app.domain.exchanges.nse_exchange_adapter import NseExchangeAdapter
from app.exceptions.insufficient_price_history_error import InsufficientPriceHistoryError
from app.exceptions.price_download_error import PriceDownloadError
from app.repositories.postgres_daily_bar_repository import PostgresDailyBarRepository
from app.repositories.postgres_symbol_repository import PostgresSymbolRepository
from app.repositories.price_source_registry import PriceSourceRegistry
from app.services.market_data_sync_service import MarketDataSyncService
from app.services.trading_calendar_service import TradingCalendarService
from tests.support.fake_price_source import FakePriceSourceRepository
from tests.support.price_frames import RELIANCE_60D, frame_dates, load_price_frame
from tests.support.recording_progress import RecordingProgress

pytestmark = pytest.mark.integration

CALENDAR_SYMBOL = "^NSEI"
VENDOR_SYMBOL = "RELIANCE.NS"
START = date(2024, 1, 1)
END = date(2024, 3, 22)
EXPECTED_SESSIONS = 60
GAP_POSITIONS = (10, 25, 40)


def _frames(symbol_frame: pd.DataFrame | None = None) -> dict[str, pd.DataFrame]:
    base = load_price_frame(RELIANCE_60D)
    return {
        CALENDAR_SYMBOL: base,
        VENDOR_SYMBOL: base if symbol_frame is None else symbol_frame,
    }


def _build(
    bar_repository: PostgresDailyBarRepository,
    exchange_adapter: NseExchangeAdapter,
    session_factory: sessionmaker[Session],
    frames: dict[str, pd.DataFrame],
    failure: Exception | None = None,
) -> tuple[TradingCalendarService, MarketDataSyncService, FakePriceSourceRepository]:
    price_source = FakePriceSourceRepository(frames, failure=failure)
    calendar_service = TradingCalendarService(bar_repository, price_source, exchange_adapter)
    registry = PriceSourceRegistry()
    registry.register(price_source)
    sync_service = MarketDataSyncService(
        bar_repository=bar_repository,
        price_source_registry=registry,
        calendar_service=calendar_service,
        exchange=exchange_adapter,
        max_listing_lag_rows=MAX_LISTING_LAG_ROWS,
        symbol_repository=PostgresSymbolRepository(session_factory),
    )
    return calendar_service, sync_service, price_source


def test_calendar_sync_is_idempotent(
    bar_repository: PostgresDailyBarRepository,
    exchange_adapter: NseExchangeAdapter,
    session_factory: sessionmaker[Session],
    clean_market_data: None,
) -> None:
    """AC-cal-1."""
    calendar_service, _, price_source = _build(
        bar_repository, exchange_adapter, session_factory, _frames()
    )

    first = calendar_service.sync_calendar(START, END)
    second = calendar_service.sync_calendar(START, END)

    assert first == EXPECTED_SESSIONS
    assert second == 0
    assert price_source.calls[0][0] == CALENDAR_SYMBOL, "the index needs no .NS suffix"


def test_symbol_sync_inserts_every_session_then_changes_nothing(
    migrated_engine: Engine,
    bar_repository: PostgresDailyBarRepository,
    exchange_adapter: NseExchangeAdapter,
    session_factory: sessionmaker[Session],
    seeded_symbol: int,
) -> None:
    """AC-ingest-1 and AC-ingest-2 in one flow: the second run must report no
    insert and no update, which is what makes a re-sync safe."""
    calendar_service, sync_service, _ = _build(
        bar_repository, exchange_adapter, session_factory, _frames()
    )
    calendar_service.sync_calendar(START, END)

    first = sync_service.sync_symbol(seeded_symbol, START, END, RecordingProgress())
    with migrated_engine.connect() as connection:
        stored = connection.execute(text("SELECT count(*) FROM daily_bars")).scalar_one()
        updated_at_before = connection.execute(
            text("SELECT max(updated_at) FROM daily_bars")
        ).scalar_one()

    second = sync_service.sync_symbol(seeded_symbol, START, END, RecordingProgress())
    with migrated_engine.connect() as connection:
        updated_at_after = connection.execute(
            text("SELECT max(updated_at) FROM daily_bars")
        ).scalar_one()

    assert (first.bars_inserted, first.bars_updated) == (EXPECTED_SESSIONS, 0)
    assert stored == EXPECTED_SESSIONS
    assert (second.bars_inserted, second.bars_updated) == (0, 0)
    assert updated_at_after == updated_at_before, "an unchanged range touches no row"


def test_a_changed_close_is_an_update_not_an_insert(
    bar_repository: PostgresDailyBarRepository,
    exchange_adapter: NseExchangeAdapter,
    session_factory: sessionmaker[Session],
    seeded_symbol: int,
) -> None:
    calendar_service, sync_service, _ = _build(
        bar_repository, exchange_adapter, session_factory, _frames()
    )
    calendar_service.sync_calendar(START, END)
    sync_service.sync_symbol(seeded_symbol, START, END, RecordingProgress())

    corrected = load_price_frame(RELIANCE_60D)
    corrected.iloc[5, corrected.columns.get_loc("close")] += 1.0
    _, corrected_sync, _ = _build(
        bar_repository, exchange_adapter, session_factory, _frames(corrected)
    )
    result = corrected_sync.sync_symbol(seeded_symbol, START, END, RecordingProgress())

    assert (result.bars_inserted, result.bars_updated) == (0, 1)


def test_interior_gaps_are_filled_and_flagged(
    migrated_engine: Engine,
    bar_repository: PostgresDailyBarRepository,
    exchange_adapter: NseExchangeAdapter,
    session_factory: sessionmaker[Session],
    seeded_symbol: int,
) -> None:
    """AC-cal-2: three sessions the vendor skipped must exist as rows carrying
    the previous close, marked is_filled, so an indicator sees a continuous
    series and a reader can still tell what was real."""
    full = load_price_frame(RELIANCE_60D)
    calendar = frame_dates(full)
    gapped = full.drop(index=[full.index[position] for position in GAP_POSITIONS])
    calendar_service, sync_service, _ = _build(
        bar_repository, exchange_adapter, session_factory, _frames(gapped)
    )
    calendar_service.sync_calendar(START, END)

    result = sync_service.sync_symbol(seeded_symbol, START, END, RecordingProgress())

    assert result.missing_trading_days == len(GAP_POSITIONS)
    with migrated_engine.connect() as connection:
        rows = connection.execute(
            text(
                "SELECT trade_date, close, is_filled FROM daily_bars "
                "WHERE symbol_id = :symbol_id ORDER BY trade_date"
            ),
            {"symbol_id": seeded_symbol},
        ).all()
    by_date = {row.trade_date: row for row in rows}
    assert len(rows) == EXPECTED_SESSIONS
    assert sum(1 for row in rows if row.is_filled) == len(GAP_POSITIONS)
    for position in GAP_POSITIONS:
        filled = by_date[calendar[position]]
        previous = by_date[calendar[position - 1]]
        assert filled.is_filled is True
        assert filled.close == previous.close


def test_a_vendor_failure_writes_no_bar(
    migrated_engine: Engine,
    bar_repository: PostgresDailyBarRepository,
    exchange_adapter: NseExchangeAdapter,
    session_factory: sessionmaker[Session],
    seeded_symbol: int,
) -> None:
    """AC-ingest-3 at the service boundary: the HTTP and job halves are
    exercised by the jobs and router cases."""
    calendar_service, _, _ = _build(bar_repository, exchange_adapter, session_factory, _frames())
    calendar_service.sync_calendar(START, END)
    _, failing_sync, _ = _build(
        bar_repository,
        exchange_adapter,
        session_factory,
        _frames(),
        failure=PriceDownloadError(details={"vendor_symbol": VENDOR_SYMBOL}),
    )

    with pytest.raises(PriceDownloadError) as raised:
        failing_sync.sync_symbol(seeded_symbol, START, END, RecordingProgress())

    assert raised.value.error_code == "ERR_PRICE_DOWNLOAD_FAILED"
    with migrated_engine.connect() as connection:
        assert connection.execute(text("SELECT count(*) FROM daily_bars")).scalar_one() == 0


def test_a_late_listing_is_rejected_rather_than_back_filled(
    bar_repository: PostgresDailyBarRepository,
    exchange_adapter: NseExchangeAdapter,
    session_factory: sessionmaker[Session],
    seeded_symbol: int,
) -> None:
    """Leading rows no fill can honestly produce: back-filling tomorrow's price
    into a period before the symbol listed would invent history."""
    full = load_price_frame(RELIANCE_60D)
    late = full.iloc[MAX_LISTING_LAG_ROWS + 2 :]
    calendar_service, sync_service, _ = _build(
        bar_repository, exchange_adapter, session_factory, _frames(late)
    )
    calendar_service.sync_calendar(START, END)

    with pytest.raises(InsufficientPriceHistoryError) as raised:
        sync_service.sync_symbol(seeded_symbol, START, END, RecordingProgress())

    assert raised.value.details["leading_filled_rows"] == MAX_LISTING_LAG_ROWS + 2


def test_a_range_outside_the_calendar_is_refused_before_any_fetch(
    bar_repository: PostgresDailyBarRepository,
    exchange_adapter: NseExchangeAdapter,
    session_factory: sessionmaker[Session],
    seeded_symbol: int,
) -> None:
    calendar_service, sync_service, price_source = _build(
        bar_repository, exchange_adapter, session_factory, _frames()
    )
    calendar_service.sync_calendar(START, END)
    calls_after_calendar = len(price_source.calls)

    with pytest.raises(Exception, match="ERR_CALENDAR_NOT_COVERED"):
        sync_service.sync_symbol(
            seeded_symbol, START, END + timedelta(days=30), RecordingProgress()
        )

    assert len(price_source.calls) == calls_after_calendar


def test_universe_sync_reports_progress_once_per_symbol(
    bar_repository: PostgresDailyBarRepository,
    exchange_adapter: NseExchangeAdapter,
    session_factory: sessionmaker[Session],
    seeded_symbol: int,
) -> None:
    calendar_service, sync_service, _ = _build(
        bar_repository, exchange_adapter, session_factory, _frames()
    )
    calendar_service.sync_calendar(START, END)
    progress = RecordingProgress()

    sync_service.sync_universe([seeded_symbol], START, END, progress)

    assert progress.fractions == [1.0]


def test_a_window_the_vendor_has_no_bars_for_writes_nothing_and_says_why(
    migrated_engine: Engine,
    bar_repository: PostgresDailyBarRepository,
    exchange_adapter: NseExchangeAdapter,
    session_factory: sessionmaker[Session],
    seeded_symbol: int,
) -> None:
    """S-25.2 G-2: a symbol listed after the window asked for, or delisted
    before it, is not a failure. Reindexing an empty frame onto the calendar
    would fill every column from nothing and write a session's worth of nulls,
    so the fetch stops and the result carries the reason the Jobs screen
    labels "nothing to fetch"."""
    calendar_service, _, _ = _build(bar_repository, exchange_adapter, session_factory, _frames())
    calendar_service.sync_calendar(START, END)
    _, sync_service, _ = _build(
        bar_repository,
        exchange_adapter,
        session_factory,
        _frames(load_price_frame(RELIANCE_60D).iloc[:0]),
    )

    result = sync_service.sync_symbol(seeded_symbol, START, END, RecordingProgress())

    assert result.is_vendor_empty is True
    assert result.bars_inserted == 0
    assert result.bars_updated == 0
    assert result.first_date is None
    with migrated_engine.connect() as connection:
        assert connection.execute(text("SELECT count(*) FROM daily_bars")).scalar_one() == 0
