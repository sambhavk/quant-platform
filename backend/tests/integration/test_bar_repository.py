"""S-6.4 reads against a real Postgres: the single data chokepoint that
replaces ML4T's util.get_data."""

from __future__ import annotations

from datetime import date

import pandas as pd
import pytest
from sqlalchemy import Engine, text

from app.domain.market.timeframe import Timeframe
from app.exceptions.missing_bar_data_error import MissingBarDataError
from app.exceptions.unknown_symbol_error import UnknownSymbolError
from app.exceptions.unsupported_timeframe_error import UnsupportedTimeframeError
from app.repositories.bar_repository_registry import BarRepositoryRegistry
from app.repositories.postgres_daily_bar_repository import PostgresDailyBarRepository
from tests.support.price_frames import RELIANCE_60D, frame_dates, load_price_frame

pytestmark = pytest.mark.integration

SYMBOL = "RELIANCE"
START = date(2024, 1, 1)
END = date(2024, 3, 22)
EXPECTED_SESSIONS = 60


@pytest.fixture
def populated(
    bar_repository: PostgresDailyBarRepository, seeded_symbol: int
) -> tuple[PostgresDailyBarRepository, int, pd.DataFrame]:
    frame = load_price_frame(RELIANCE_60D)
    bar_repository.insert_trading_days(frame_dates(frame))
    bar_repository.upsert_bars(seeded_symbol, frame)
    return bar_repository, seeded_symbol, frame


def test_close_series_is_named_after_the_symbol_and_indexed_by_session(
    populated: tuple[PostgresDailyBarRepository, int, pd.DataFrame],
) -> None:
    repository, _, frame = populated

    series = repository.get_close_series(SYMBOL, START, END)

    assert series.name == SYMBOL
    assert series.dtype == "float64"
    assert len(series) == EXPECTED_SESSIONS
    assert isinstance(series.index, pd.DatetimeIndex)
    assert series.iloc[0] == pytest.approx(float(frame["close"].iloc[0]))
    assert series.iloc[-1] == pytest.approx(float(frame["close"].iloc[-1]))


def test_bar_frame_returns_only_the_requested_columns(
    populated: tuple[PostgresDailyBarRepository, int, pd.DataFrame],
) -> None:
    repository, _, _ = populated

    frame = repository.get_bar_frame(SYMBOL, START, END, ("high", "low"))

    assert list(frame.columns) == ["high", "low"]
    assert (frame["high"] >= frame["low"]).all()


def test_a_symbol_is_resolved_case_insensitively(
    populated: tuple[PostgresDailyBarRepository, int, pd.DataFrame],
) -> None:
    repository, _, _ = populated

    assert len(repository.get_close_series("reliance", START, END)) == EXPECTED_SESSIONS


def test_an_unknown_symbol_is_a_typed_error(
    bar_repository: PostgresDailyBarRepository, clean_market_data: None
) -> None:
    with pytest.raises(UnknownSymbolError) as raised:
        bar_repository.get_close_series("NOSUCH", START, END)
    assert raised.value.http_status == 404


def test_a_range_with_no_row_is_a_typed_error(
    populated: tuple[PostgresDailyBarRepository, int, pd.DataFrame],
) -> None:
    repository, _, _ = populated

    with pytest.raises(MissingBarDataError) as raised:
        repository.get_close_series(SYMBOL, date(2020, 1, 1), date(2020, 2, 1))
    assert raised.value.error_code == "ERR_NO_BAR_DATA"


def test_coverage_reports_the_stored_span(
    populated: tuple[PostgresDailyBarRepository, int, pd.DataFrame],
) -> None:
    repository, symbol_id, frame = populated

    coverage = repository.get_symbol_coverage(symbol_id)

    assert coverage.bar_count == EXPECTED_SESSIONS
    assert coverage.first_date == frame.index[0].date()
    assert coverage.last_date == frame.index[-1].date()


def test_upsert_writes_the_denormalized_exchange_id(
    migrated_engine: Engine,
    populated: tuple[PostgresDailyBarRepository, int, pd.DataFrame],
) -> None:
    """The composite foreign key to trading_days only holds because the sync
    writes exchange_id onto every bar row (S-7.3)."""
    with migrated_engine.connect() as connection:
        distinct = connection.execute(
            text("SELECT count(DISTINCT exchange_id) FROM daily_bars")
        ).scalar_one()
        orphans = connection.execute(
            text(
                "SELECT count(*) FROM daily_bars b LEFT JOIN trading_days d "
                "ON d.exchange_id = b.exchange_id AND d.trade_date = b.trade_date "
                "WHERE d.trade_date IS NULL"
            )
        ).scalar_one()
    assert distinct == 1
    assert orphans == 0


def test_registry_resolves_by_timeframe(
    bar_repository: PostgresDailyBarRepository,
) -> None:
    registry = BarRepositoryRegistry()
    registry.register(bar_repository)

    assert registry.get(Timeframe.DAILY) is bar_repository
    with pytest.raises(UnsupportedTimeframeError):
        registry.get("5m")  # type: ignore[arg-type]
