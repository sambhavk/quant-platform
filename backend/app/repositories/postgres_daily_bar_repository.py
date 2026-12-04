"""Daily bars in Postgres.

Every query selects explicit columns; there is no SELECT * and no SQL built by
string formatting, which is the injection control of S-14. The exchange
adapter is a constructor argument rather than a module constant, so the
denormalized exchange_id and the calendar's provenance symbol come from the
venue the caller resolved.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from typing import Any, Final

import pandas as pd
from sqlalchemy import CursorResult, delete, func, literal_column, select, text
from sqlalchemy import or_ as sa_or
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, sessionmaker

from app.constants.market import CLOSE_COLUMN, DATE_INDEX_NAME, PRICE_COLUMNS
from app.domain.exchanges.exchange_adapter import ExchangeAdapter
from app.domain.market.timeframe import Timeframe
from app.exceptions.missing_bar_data_error import MissingBarDataError
from app.exceptions.unknown_exchange_error import UnknownExchangeError
from app.exceptions.unknown_symbol_error import UnknownSymbolError
from app.models.api.bar_coverage import BarCoverage
from app.models.api.bar_storage_row import BarStorageRow
from app.models.api.bar_upsert_result import BarUpsertResult
from app.models.orm.daily_bar import DailyBar
from app.models.orm.exchange import Exchange
from app.models.orm.strategy import Strategy
from app.models.orm.symbol import Symbol
from app.models.orm.trading_day import TradingDay
from app.repositories.bar_repository import BarRepository

UPSERT_COLUMNS = ("open", "high", "low", "close", "volume", "is_filled")
# Postgres sets xmax to zero on a row the statement inserted and to the
# updating transaction id on a row it updated, which is how one upsert
# reports its inserts and its updates separately.
WAS_INSERTED = text("(xmax = 0) AS was_inserted")
IS_FILLED_COLUMN = "is_filled"


# The composite reference pg_column_size needs to measure a whole row, which
# is the table name used as a value rather than a column list.
DAILY_BARS_COMPOSITE: Final = "daily_bars"
NO_BYTES: Final = 0
NO_ROWS_DELETED: Final = 0
NO_ROWS_COUNTED: Final = 0
# Carried bars inside whatever group the enclosing query selects. A filtered
# aggregate rather than a second query, so one read answers both how much
# history a symbol holds and how much of it the vendor never supplied.
_FILLED_BAR_COUNT: Final = func.count().filter(DailyBar.is_filled.is_(True))


class PostgresDailyBarRepository(BarRepository):
    def __init__(self, session_factory: sessionmaker[Session], exchange: ExchangeAdapter) -> None:
        self._session_factory = session_factory
        self._exchange = exchange
        self._exchange_id: int | None = None

    @property
    def timeframe(self) -> Timeframe:
        return Timeframe.DAILY

    # --- writes ------------------------------------------------------------

    def upsert_bars(self, symbol_id: int, bars: pd.DataFrame) -> BarUpsertResult:
        """ON CONFLICT DO UPDATE only where a value actually differs, so
        re-running an unchanged range reports bars_updated = 0."""
        if bars.empty:
            return BarUpsertResult(bars_inserted=0, bars_updated=0)
        with self._session_factory() as session:
            exchange_id = self._resolve_exchange_id(session)
            rows = self._bar_rows(symbol_id, exchange_id, bars)
            statement = insert(DailyBar).values(rows)
            excluded = statement.excluded
            differs = sa_or(
                *[
                    DailyBar.__table__.c[column].is_distinct_from(excluded[column])
                    for column in UPSERT_COLUMNS
                ]
            )
            upsert = statement.on_conflict_do_update(
                index_elements=[DailyBar.symbol_id, DailyBar.trade_date],
                set_={column: excluded[column] for column in UPSERT_COLUMNS}
                | {"updated_at": func.now()},
                where=differs,
            ).returning(DailyBar.trade_date, WAS_INSERTED)
            touched = session.execute(upsert).all()
            session.commit()
        inserted = sum(1 for _, was_inserted in touched if was_inserted)
        return BarUpsertResult(bars_inserted=inserted, bars_updated=len(touched) - inserted)

    def insert_trading_days(self, trade_dates: list[date]) -> int:
        if not trade_dates:
            return 0
        with self._session_factory() as session:
            exchange_id = self._resolve_exchange_id(session)
            statement = (
                insert(TradingDay)
                .values(
                    [
                        {
                            "exchange_id": exchange_id,
                            "trade_date": trade_date,
                            "source_symbol": self._exchange.calendar_source_symbol,
                        }
                        for trade_date in sorted(set(trade_dates))
                    ]
                )
                .on_conflict_do_nothing(
                    index_elements=[TradingDay.exchange_id, TradingDay.trade_date]
                )
                .returning(TradingDay.trade_date)
            )
            inserted = len(session.execute(statement).all())
            session.commit()
        return inserted

    # --- reads -------------------------------------------------------------

    def get_trading_days(self, start_date: date, end_date: date) -> list[date]:
        with self._session_factory() as session:
            exchange_id = self._resolve_exchange_id(session)
            statement = (
                select(TradingDay.trade_date)
                .where(
                    TradingDay.exchange_id == exchange_id,
                    TradingDay.trade_date >= start_date,
                    TradingDay.trade_date <= end_date,
                )
                .order_by(TradingDay.trade_date)
            )
            return list(session.scalars(statement).all())

    def get_close_series(self, symbol: str, start_date: date, end_date: date) -> pd.Series:
        frame = self.get_bar_frame(symbol, start_date, end_date, (CLOSE_COLUMN,))
        series = frame[CLOSE_COLUMN].astype(float)
        series.name = symbol
        return series

    def get_bar_frame(
        self, symbol: str, start_date: date, end_date: date, columns: tuple[str, ...]
    ) -> pd.DataFrame:
        unknown = [column for column in columns if column not in PRICE_COLUMNS]
        if unknown:
            raise MissingBarDataError(details={"symbol": symbol, "unknown_columns": unknown})
        with self._session_factory() as session:
            symbol_id = self._resolve_symbol_id(session, symbol)
            selected = [DailyBar.trade_date, *[DailyBar.__table__.c[name] for name in columns]]
            statement = (
                select(*selected)
                .where(
                    DailyBar.symbol_id == symbol_id,
                    DailyBar.trade_date >= start_date,
                    DailyBar.trade_date <= end_date,
                )
                .order_by(DailyBar.trade_date)
            )
            rows: Sequence[object] = session.execute(statement).all()
            calendar = self.get_trading_days(start_date, end_date)
        if not rows:
            raise MissingBarDataError(
                details={
                    "symbol": symbol,
                    "start_date": str(start_date),
                    "end_date": str(end_date),
                }
            )
        frame = pd.DataFrame(rows, columns=[DATE_INDEX_NAME, *columns])
        frame[DATE_INDEX_NAME] = pd.to_datetime(frame[DATE_INDEX_NAME])
        frame = frame.set_index(DATE_INDEX_NAME).astype(float)
        if calendar:
            frame = frame.reindex(pd.DatetimeIndex(pd.to_datetime(pd.Series(calendar))))
            frame.index.name = DATE_INDEX_NAME
        return frame.ffill().bfill()

    def count_bars(self, symbol: str, start_date: date, end_date: date) -> int:
        """Counts rather than loads: the fetch plan needs the number only, and
        a warmup-extended span can run to thousands of bars. An unknown ticker
        counts zero instead of raising, because planning a fetch for a symbol
        that was never fetched is the whole point."""
        with self._session_factory() as session:
            symbol_id = session.execute(
                select(Symbol.id).where(Symbol.symbol == symbol)
            ).scalar_one_or_none()
            if symbol_id is None:
                return 0
            return int(
                session.execute(
                    select(func.count())
                    .select_from(DailyBar)
                    .where(
                        DailyBar.symbol_id == symbol_id,
                        DailyBar.trade_date >= start_date,
                        DailyBar.trade_date <= end_date,
                    )
                ).scalar_one()
            )

    def list_bar_storage(self, limit: int, offset: int) -> tuple[BarStorageRow, ...]:
        """One grouped read. `estimated_bytes` is the sum of the stored row
        widths `pg_column_size` reports, which is an estimate because it
        counts the rows and not the pages, the indexes or the free space -
        which is why the screen labels it one."""
        stored_bytes = func.coalesce(
            func.sum(func.pg_column_size(literal_column(DAILY_BARS_COMPOSITE))), NO_BYTES
        )
        statement = (
            select(
                Symbol.id,
                Symbol.symbol,
                func.count(DailyBar.trade_date),
                stored_bytes,
                func.min(DailyBar.trade_date),
                func.max(DailyBar.trade_date),
                select(func.count())
                .select_from(Strategy)
                .where(Strategy.symbol_id == Symbol.id)
                .correlate(Symbol)
                .scalar_subquery(),
            )
            .join(DailyBar, DailyBar.symbol_id == Symbol.id)
            .group_by(Symbol.id, Symbol.symbol)
            .order_by(stored_bytes.desc(), Symbol.symbol)
            .limit(limit)
            .offset(offset)
        )
        with self._session_factory() as session:
            rows = session.execute(statement).all()
        return tuple(
            BarStorageRow(
                symbol_id=row[0],
                symbol=row[1],
                session_count=int(row[2]),
                estimated_bytes=int(row[3]),
                first_date=row[4],
                last_date=row[5],
                used_by_strategy_count=int(row[6]),
            )
            for row in rows
        )

    def count_stored_symbols(self) -> int:
        statement = select(func.count(func.distinct(DailyBar.symbol_id)))
        with self._session_factory() as session:
            return int(session.execute(statement).scalar_one())

    def delete_symbol_bars(self, symbol_id: int) -> int:
        with self._session_factory() as session:
            deleted: CursorResult[Any] = session.execute(  # type: ignore[assignment]
                delete(DailyBar).where(DailyBar.symbol_id == symbol_id)
            )
            session.commit()
            return int(deleted.rowcount)

    def list_coverage(self, symbol_ids: Sequence[int]) -> dict[int, BarCoverage]:
        if not symbol_ids:
            return {}
        statement = (
            select(
                DailyBar.symbol_id,
                func.min(DailyBar.trade_date),
                func.max(DailyBar.trade_date),
                func.count(DailyBar.trade_date),
                _FILLED_BAR_COUNT,
            )
            .where(DailyBar.symbol_id.in_(symbol_ids))
            .group_by(DailyBar.symbol_id)
        )
        with self._session_factory() as session:
            rows = session.execute(statement).all()
        return {
            int(symbol_id): BarCoverage(
                first_date=first_date,
                last_date=last_date,
                bar_count=int(bar_count),
                filled_bar_count=int(filled_bar_count),
            )
            for symbol_id, first_date, last_date, bar_count, filled_bar_count in rows
        }

    def get_symbol_coverage(self, symbol_id: int) -> BarCoverage:
        with self._session_factory() as session:
            statement = select(
                func.min(DailyBar.trade_date),
                func.max(DailyBar.trade_date),
                func.count(DailyBar.trade_date),
                _FILLED_BAR_COUNT,
            ).where(DailyBar.symbol_id == symbol_id)
            first_date, last_date, bar_count, filled_bar_count = session.execute(statement).one()
        return BarCoverage(
            first_date=first_date,
            last_date=last_date,
            bar_count=bar_count,
            filled_bar_count=int(filled_bar_count),
        )

    def count_filled_bars(self, symbol: str, start_date: date, end_date: date) -> int:
        """How many of the stored bars inside the range are carried rather
        than fetched. Counted the same way and under the same unknown-ticker
        rule as count_bars, so the two are always comparable: a ticker with no
        row at all counts zero bars and zero carried bars, and the caller that
        needs to tell that apart from a fully real window reads both."""
        with self._session_factory() as session:
            symbol_id = session.execute(
                select(Symbol.id).where(Symbol.symbol == symbol)
            ).scalar_one_or_none()
            if symbol_id is None:
                return NO_ROWS_COUNTED
            return int(
                session.execute(
                    select(func.count())
                    .select_from(DailyBar)
                    .where(
                        DailyBar.symbol_id == symbol_id,
                        DailyBar.trade_date >= start_date,
                        DailyBar.trade_date <= end_date,
                        DailyBar.is_filled.is_(True),
                    )
                ).scalar_one()
            )

    # --- helpers -----------------------------------------------------------

    def _resolve_exchange_id(self, session: Session) -> int:
        if self._exchange_id is None:
            statement = select(Exchange.id).where(Exchange.key == self._exchange.key)
            resolved = session.scalars(statement).one_or_none()
            if resolved is None:
                raise UnknownExchangeError(details={"exchange_key": self._exchange.key})
            self._exchange_id = resolved
        return self._exchange_id

    def _resolve_symbol_id(self, session: Session, symbol: str) -> int:
        normalized = self._exchange.normalize_symbol(symbol)
        statement = select(Symbol.id).where(
            Symbol.exchange_id == self._resolve_exchange_id(session),
            Symbol.symbol == normalized,
        )
        resolved = session.scalars(statement).one_or_none()
        if resolved is None:
            raise UnknownSymbolError(details={"symbol": symbol, "exchange": self._exchange.key})
        return resolved

    @staticmethod
    def _bar_rows(symbol_id: int, exchange_id: int, bars: pd.DataFrame) -> list[dict[str, object]]:
        is_filled_known = IS_FILLED_COLUMN in bars.columns
        return [
            {
                "symbol_id": symbol_id,
                "exchange_id": exchange_id,
                "trade_date": index.date() if hasattr(index, "date") else index,
                "open": float(row["open"]),
                "high": float(row["high"]),
                "low": float(row["low"]),
                "close": float(row["close"]),
                "volume": int(row["volume"]),
                "is_filled": bool(row[IS_FILLED_COLUMN]) if is_filled_known else False,
            }
            for index, row in bars.iterrows()
        ]
