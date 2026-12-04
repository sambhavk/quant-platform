"""bar_adjustment_spans against a real database: what the table
rejects, and what a symbol with no recorded span reads back as. The database
is part of the unit under test here, so nothing is mocked."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, date, datetime

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.constants.price_adjustment import ADJUSTMENT_BASIS_AUTO_ADJUSTED
from app.models.api.bar_adjustment_span_record import BarAdjustmentSpanRecord
from app.repositories.postgres_bar_adjustment_span_repository import (
    PostgresBarAdjustmentSpanRepository,
)

pytestmark = pytest.mark.integration

VENDOR_KEY = "yfinance"
SPAN_START = date(2024, 1, 2)
SPAN_END = date(2024, 6, 28)
JOIN_DATE = date(2024, 1, 2)
CLOSE_BEFORE = 2400.0
CLOSE_AFTER = 1200.0
MISSING_SYMBOL_ID = -1
NO_SPANS = 0
ONE_SPAN = 1
INSERT_SPAN = (
    "INSERT INTO bar_adjustment_spans (symbol_id, vendor_key, adjustment_basis, "
    "span_start_date, span_end_date, fetched_at) VALUES (:symbol_id, :vendor_key, "
    ":adjustment_basis, :span_start_date, :span_end_date, now())"
)


@pytest.fixture
def symbol_id(migrated_engine: Engine) -> Iterator[int]:
    with migrated_engine.begin() as connection:
        exchange_id = connection.execute(
            text("SELECT id FROM exchanges WHERE key = 'NSE'")
        ).scalar_one()
        created = connection.execute(
            text(
                "INSERT INTO symbols (symbol, vendor_symbol, exchange_id) "
                "VALUES ('ADJSPAN', 'ADJSPAN.NS', :exchange_id) "
                "ON CONFLICT (exchange_id, symbol) DO UPDATE SET is_active = true RETURNING id"
            ),
            {"exchange_id": exchange_id},
        ).scalar_one()
    yield int(created)
    with migrated_engine.begin() as connection:
        connection.execute(text("DELETE FROM symbols WHERE id = :id"), {"id": created})


def _repository(migrated_engine: Engine) -> PostgresBarAdjustmentSpanRepository:
    return PostgresBarAdjustmentSpanRepository(sessionmaker(bind=migrated_engine))


def _span(symbol_id: int, is_join_discontinuous: bool) -> BarAdjustmentSpanRecord:
    return BarAdjustmentSpanRecord(
        symbol_id=symbol_id,
        vendor_key=VENDOR_KEY,
        adjustment_basis=ADJUSTMENT_BASIS_AUTO_ADJUSTED,
        span_start_date=SPAN_START,
        span_end_date=SPAN_END,
        fetched_at=datetime.now(UTC),
        join_date=JOIN_DATE,
        join_close_before=CLOSE_BEFORE,
        join_close_after=CLOSE_AFTER,
        is_join_discontinuous=is_join_discontinuous,
    )


def test_a_symbol_with_no_recorded_span_reads_back_as_absent(migrated_engine: Engine) -> None:
    """The state every bar written before this table existed is in. Absent, so
    a reader reports "not recorded" rather than printing a basis or a zero."""
    assert _repository(migrated_engine).get_latest_span(MISSING_SYMBOL_ID) is None


def test_a_recorded_span_reads_back_with_its_basis_and_join(
    migrated_engine: Engine, symbol_id: int
) -> None:
    repository = _repository(migrated_engine)

    repository.record_span(_span(symbol_id, is_join_discontinuous=True))

    latest = repository.get_latest_span(symbol_id)
    assert latest is not None
    assert latest.adjustment_basis == ADJUSTMENT_BASIS_AUTO_ADJUSTED
    assert latest.join_date == JOIN_DATE
    assert latest.join_close_before == CLOSE_BEFORE
    assert latest.join_close_after == CLOSE_AFTER
    assert repository.count_discontinuous_spans(symbol_id) == ONE_SPAN


def test_a_continuous_span_is_not_counted_as_a_discontinuity(
    migrated_engine: Engine, symbol_id: int
) -> None:
    repository = _repository(migrated_engine)

    repository.record_span(_span(symbol_id, is_join_discontinuous=False))

    assert repository.count_discontinuous_spans(symbol_id) == NO_SPANS


def test_the_database_rejects_an_unknown_adjustment_basis(
    migrated_engine: Engine, symbol_id: int
) -> None:
    with pytest.raises(IntegrityError), migrated_engine.begin() as connection:
        connection.execute(
            text(INSERT_SPAN),
            {
                "symbol_id": symbol_id,
                "vendor_key": VENDOR_KEY,
                "adjustment_basis": "adjusted_somehow",
                "span_start_date": SPAN_START,
                "span_end_date": SPAN_END,
            },
        )


def test_the_database_rejects_an_inverted_span(migrated_engine: Engine, symbol_id: int) -> None:
    with pytest.raises(IntegrityError), migrated_engine.begin() as connection:
        connection.execute(
            text(INSERT_SPAN),
            {
                "symbol_id": symbol_id,
                "vendor_key": VENDOR_KEY,
                "adjustment_basis": ADJUSTMENT_BASIS_AUTO_ADJUSTED,
                "span_start_date": SPAN_END,
                "span_end_date": SPAN_START,
            },
        )


def test_the_database_rejects_a_span_for_an_unknown_symbol(migrated_engine: Engine) -> None:
    with pytest.raises(IntegrityError), migrated_engine.begin() as connection:
        connection.execute(
            text(INSERT_SPAN),
            {
                "symbol_id": MISSING_SYMBOL_ID,
                "vendor_key": VENDOR_KEY,
                "adjustment_basis": ADJUSTMENT_BASIS_AUTO_ADJUSTED,
                "span_start_date": SPAN_START,
                "span_end_date": SPAN_END,
            },
        )
