"""Calendar alignment must never fill a leading gap from a later bar.

A backward fill puts a price from the end of the window at its start, which is
the one look-ahead no purge gap can undo: every indicator, label and trade
computed from those first sessions is then a function of the future. The rule
checked here is that leading sessions with no prior bar are trimmed away, while
interior gaps are still carried forward from the last real close.
"""

from __future__ import annotations

from datetime import date, timedelta

import pandas as pd
import pytest

from app.constants.market import PRICE_COLUMNS
from app.domain.exchanges.exchange_settings import ExchangeSettings
from app.domain.exchanges.nse_exchange_adapter import NseExchangeAdapter
from app.exceptions.insufficient_price_history_error import InsufficientPriceHistoryError
from app.models.api.symbol_record import SymbolRecord
from app.repositories.price_source_registry import PriceSourceRegistry
from app.services.market_data_sync_service import IS_FILLED_COLUMN, MarketDataSyncService
from app.services.trading_calendar_service import TradingCalendarService
from tests.support.fake_bar_repository import FakeBarRepository
from tests.support.fake_price_source import FakePriceSourceRepository
from tests.support.recording_progress import RecordingProgress
from tests.support.recording_symbol_repository import RecordingSymbolRepository

CALENDAR_SYMBOL = "^NSEI"
SYMBOL = "RELIANCE"
VENDOR_SYMBOL = "RELIANCE.NS"
SYMBOL_ID = 1
EXCHANGE_KEY = "NSE"
VENDOR_KEY = "yfinance"
SESSION_COUNT = 40
FIRST_SESSION = date(2024, 1, 1)
MAX_LISTING_LAG_ROWS = 5
FIRST_CLOSE = 100.0
CLOSE_STEP = 1.0
INTERIOR_GAP_INDEX = 20


def _sessions() -> list[date]:
    sessions: list[date] = []
    cursor = FIRST_SESSION
    while len(sessions) < SESSION_COUNT:
        if cursor.weekday() < 5:
            sessions.append(cursor)
        cursor += timedelta(days=1)
    return sessions


SESSIONS = _sessions()


class _SymbolRepositoryHoldingOneRecord(RecordingSymbolRepository):
    """The service looks the symbol up by id, which the recording fake refuses
    because no other case needs it."""

    def __init__(self, record: SymbolRecord) -> None:
        super().__init__(record)
        self._held = record

    def get(self, symbol_id: int) -> SymbolRecord:
        del symbol_id
        return self._held


def _vendor_frame(sessions: list[date]) -> pd.DataFrame:
    """A strictly rising close per session, so which bar a value came from is
    readable from the value itself."""
    closes = [FIRST_CLOSE + CLOSE_STEP * offset for offset in range(len(sessions))]
    return pd.DataFrame(
        dict.fromkeys(PRICE_COLUMNS, closes),
        index=pd.DatetimeIndex(pd.to_datetime(pd.Series(sessions))),
    )


def _sync(
    vendor_sessions: list[date], listed_on: date | None = None
) -> tuple[FakeBarRepository, pd.DataFrame]:
    bar_repository = FakeBarRepository(SESSIONS)
    price_source = FakePriceSourceRepository(
        {
            CALENDAR_SYMBOL: _vendor_frame(SESSIONS),
            VENDOR_SYMBOL: _vendor_frame(vendor_sessions),
        }
    )
    registry = PriceSourceRegistry()
    registry.register(price_source)
    exchange = NseExchangeAdapter(
        ExchangeSettings(
            calendar_source_symbol=CALENDAR_SYMBOL,
            benchmark_symbol=CALENDAR_SYMBOL,
            trading_days_per_year=252,
        )
    )
    service = MarketDataSyncService(
        bar_repository=bar_repository,
        price_source_registry=registry,
        calendar_service=TradingCalendarService(bar_repository, price_source, exchange),
        exchange=exchange,
        max_listing_lag_rows=MAX_LISTING_LAG_ROWS,
        symbol_repository=_SymbolRepositoryHoldingOneRecord(
            SymbolRecord(
                symbol=SYMBOL,
                vendor_symbol=VENDOR_SYMBOL,
                exchange_key=EXCHANGE_KEY,
                vendor_key=VENDOR_KEY,
                listed_on=listed_on,
                id=SYMBOL_ID,
            )
        ),
    )
    service.sync_symbol(SYMBOL_ID, SESSIONS[0], SESSIONS[-1], RecordingProgress())
    _, written = bar_repository.upserts[-1]
    return bar_repository, written


def test_a_leading_gap_is_trimmed_rather_than_filled_from_a_later_bar() -> None:
    """The defect: a backward fill gave the first sessions the price of the
    symbol's first real bar, which the window had no way of knowing."""
    leading_gap = MAX_LISTING_LAG_ROWS - 1
    _, written = _sync(SESSIONS[leading_gap:])

    assert written.index[0] == pd.Timestamp(SESSIONS[leading_gap])
    assert len(written) == SESSION_COUNT - leading_gap
    assert float(written["close"].iloc[0]) == FIRST_CLOSE


def test_an_interior_gap_is_still_carried_forward_and_marked() -> None:
    """Forward-filling an interior gap uses only prices the session already
    had, so it stays: dropping it would leave an indicator with a hole."""
    with_gap = [session for index, session in enumerate(SESSIONS) if index != INTERIOR_GAP_INDEX]
    _, written = _sync(with_gap)

    assert len(written) == SESSION_COUNT
    gap_row = written.iloc[INTERIOR_GAP_INDEX]
    assert bool(gap_row[IS_FILLED_COLUMN]) is True
    assert float(gap_row["close"]) == float(written["close"].iloc[INTERIOR_GAP_INDEX - 1])


def test_a_leading_gap_longer_than_the_listing_lag_is_refused() -> None:
    """Past the listing lag the trim is no longer a holiday-edge artefact: the
    caller asked for history that predates the symbol."""
    leading_gap = MAX_LISTING_LAG_ROWS + 2

    with pytest.raises(InsufficientPriceHistoryError) as raised:
        _sync(SESSIONS[leading_gap:])

    assert raised.value.details["leading_unfillable_rows"] == leading_gap
    assert raised.value.details["max_listing_lag_rows"] == MAX_LISTING_LAG_ROWS


def test_a_symbol_with_a_known_listing_date_keeps_its_trimmed_window() -> None:
    """listed_on accounts for the missing history, so the long leading gap is
    trimmed instead of refused - but it is still never back-filled."""
    leading_gap = MAX_LISTING_LAG_ROWS + 2

    _, written = _sync(SESSIONS[leading_gap:], listed_on=SESSIONS[leading_gap])

    assert written.index[0] == pd.Timestamp(SESSIONS[leading_gap])
    assert not written[list(PRICE_COLUMNS)].isna().to_numpy().any()
