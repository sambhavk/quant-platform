"""Backtest runs and their two child tables in Postgres (S-6.16.3, S-7.7,
S-7.8).

One period is one transaction: the run row, its equity curve and its trade log
commit together, so a reader never sees a run row whose curve is half written,
and a failure in the third period leaves the first two readable rather than
rolling back work the user can use.

The six promoted metric columns are derived here from the metrics document that
the same statement writes, never taken from the caller separately: a row whose
sharpe_ratio column disagrees with metrics['sharpe_ratio'] is the defect this
shape exists to make impossible (S-7.7). The equity curve is inserted with
executemany in batches of EQUITY_INSERT_BATCH_SIZE (S-7.8).
"""

from __future__ import annotations

import uuid
from collections.abc import Iterator, Mapping, Sequence
from datetime import date
from decimal import Decimal
from typing import Any, Final

import pandas as pd
from sqlalchemy import Select, case, desc, func, insert, select
from sqlalchemy.orm import Session, sessionmaker

from app.constants.endpoints import RUN_SORT_KEY_CREATED_AT
from app.constants.market import ORDERED_PERIODS
from app.constants.simulation import (
    EQUITY_INSERT_BATCH_SIZE,
    METRIC_KEY_FINAL_VALUE,
    PROMOTED_METRIC_KEYS,
    TRADE_LOG_COLUMN_CASH_AFTER,
    TRADE_LOG_COLUMN_COST_TOTAL,
    TRADE_LOG_COLUMN_POSITION_AFTER,
    TRADE_LOG_COLUMN_PRICE,
    TRADE_LOG_COLUMN_SHARES,
    TRADE_LOG_COLUMN_SIDE,
    TRADE_LOG_COLUMN_SYMBOL,
    TRADE_LOG_COLUMN_TRADE_DATE,
)
from app.domain.metrics.performance_metrics import PerformanceMetrics
from app.exceptions.run_not_found_error import RunNotFoundError
from app.exceptions.unknown_symbol_error import UnknownSymbolError
from app.models.api.backtest_run_row import BacktestRunRow
from app.models.api.equity_point_row import EquityPointRow
from app.models.api.period_outcome import PeriodOutcome
from app.models.api.trade_row import TradeRow
from app.models.orm.backtest_equity_point import BacktestEquityPoint
from app.models.orm.backtest_run import BacktestRun
from app.models.orm.backtest_trade import BacktestTrade
from app.models.orm.strategy import Strategy
from app.models.orm.strategy_version import StrategyVersion
from app.models.orm.symbol import Symbol
from app.repositories.backtest_run_repository import BacktestRunRepository

BENCHMARK_COLUMN_PREFIX: Final = "benchmark_"
BENCHMARK_PROMOTED_METRIC_KEYS: Final[tuple[str, ...]] = tuple(
    key for key in PROMOTED_METRIC_KEYS if key != METRIC_KEY_FINAL_VALUE
)

EQUITY_COLUMN_TRADE_DATE: Final = "trade_date"
EQUITY_COLUMN_PORTFOLIO_VALUE: Final = "portfolio_value"
EQUITY_COLUMN_BENCHMARK_VALUE: Final = "benchmark_value"
EQUITY_COLUMN_CASH: Final = "cash"
EQUITY_COLUMN_DRAWDOWN: Final = "drawdown"
EQUITY_DECIMAL_COLUMNS: Final[tuple[str, ...]] = (
    EQUITY_COLUMN_PORTFOLIO_VALUE,
    EQUITY_COLUMN_BENCHMARK_VALUE,
    EQUITY_COLUMN_CASH,
)
TRADE_COLUMN_COST_BREAKDOWN: Final = "cost_breakdown"

_RUN_COLUMNS = (
    BacktestRun.id,
    BacktestRun.run_group_id,
    BacktestRun.strategy_version_id,
    BacktestRun.trained_model_id,
    BacktestRun.job_id,
    BacktestRun.period,
    BacktestRun.start_date,
    BacktestRun.end_date,
    BacktestRun.starting_capital,
    BacktestRun.exchange_id,
    BacktestRun.timeframe,
    BacktestRun.cost_model_key,
    BacktestRun.cost_model_config,
    BacktestRun.impact_model_key,
    BacktestRun.position_sizer_key,
    BacktestRun.benchmark_policy_key,
    BacktestRun.seed,
    BacktestRun.simulation_config,
    BacktestRun.metrics,
    BacktestRun.benchmark_metrics,
    BacktestRun.trade_count,
    BacktestRun.total_cost,
    BacktestRun.created_at,
    # Denormalized onto every run row because the Runs list and the run header
    # print the strategy's name, kind, version number and ticker, and reading
    # them per row was four joins the caller had to make itself (S-25.2 G-3).
    Strategy.id,
    Strategy.name,
    Strategy.kind,
    StrategyVersion.version_number,
    Symbol.symbol,
)


_SORT_COLUMNS: Final[dict[str, Any]] = {
    RUN_SORT_KEY_CREATED_AT: BacktestRun.created_at,
    **{key: getattr(BacktestRun, key) for key in PROMOTED_METRIC_KEYS},
}


def _as_date(value: Any) -> date:
    """A frame column may carry a date or a datetime64, and both tables store a
    plain date."""
    converted: date = pd.to_datetime(value).date()
    return converted


class PostgresBacktestRunRepository(BacktestRunRepository):
    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    # --- writes ------------------------------------------------------------

    def save_period(self, header: BacktestRunRow, outcome: PeriodOutcome) -> int:
        with self._session_factory() as session:
            run = BacktestRun(
                run_group_id=header.run_group_id,
                strategy_version_id=header.strategy_version_id,
                trained_model_id=header.trained_model_id,
                job_id=header.job_id,
                period=header.period,
                start_date=header.start_date,
                end_date=header.end_date,
                starting_capital=header.starting_capital,
                exchange_id=header.exchange_id,
                timeframe=header.timeframe,
                cost_model_key=header.cost_model_key,
                cost_model_config=header.cost_model_config,
                impact_model_key=header.impact_model_key,
                position_sizer_key=header.position_sizer_key,
                benchmark_policy_key=header.benchmark_policy_key,
                seed=header.seed,
                simulation_config=header.simulation_config,
                metrics=dict(outcome.metrics.values),
                benchmark_metrics=dict(outcome.benchmark_metrics.values),
                trade_count=outcome.trade_count,
                total_cost=outcome.total_cost,
                **self._promoted_columns(outcome.metrics),
                **self._benchmark_promoted_columns(outcome.benchmark_metrics),
            )
            session.add(run)
            session.flush()
            backtest_run_id = run.id
            self._insert_equity(session, backtest_run_id, outcome.equity)
            self._insert_trades(session, backtest_run_id, header.exchange_id, outcome.trades)
            session.commit()
        return backtest_run_id

    # --- reads -------------------------------------------------------------

    def get(self, backtest_run_id: int) -> BacktestRunRow:
        statement = self._run_select().where(BacktestRun.id == backtest_run_id)
        with self._session_factory() as session:
            row = session.execute(statement).one_or_none()
        if row is None:
            raise RunNotFoundError(details={"backtest_run_id": backtest_run_id})
        return self._to_row(row)

    def list_by_group(self, run_group_id: uuid.UUID) -> tuple[BacktestRunRow, ...]:
        period_order = case(
            {period: index for index, period in enumerate(ORDERED_PERIODS)},
            value=BacktestRun.period,
        )
        statement = (
            self._run_select()
            .where(BacktestRun.run_group_id == run_group_id)
            .order_by(period_order)
        )
        with self._session_factory() as session:
            rows = session.execute(statement).all()
        return tuple(self._to_row(row) for row in rows)

    def get_many(self, backtest_run_ids: tuple[int, ...]) -> tuple[BacktestRunRow, ...]:
        statement = self._run_select().where(BacktestRun.id.in_(backtest_run_ids))
        with self._session_factory() as session:
            rows = session.execute(statement).all()
        by_id = {row[0]: self._to_row(row) for row in rows}
        missing = [run_id for run_id in backtest_run_ids if run_id not in by_id]
        if missing:
            raise RunNotFoundError(details={"backtest_run_id": missing[0], "missing": missing})
        return tuple(by_id[run_id] for run_id in backtest_run_ids)

    def list_runs(
        self,
        limit: int,
        offset: int,
        strategy_id: int | None = None,
        period: str | None = None,
        order_by: str = RUN_SORT_KEY_CREATED_AT,
    ) -> tuple[BacktestRunRow, ...]:
        statement = (
            self._filtered(self._run_select(), strategy_id, period)
            .order_by(desc(_SORT_COLUMNS[order_by]), desc(BacktestRun.id))
            .limit(limit)
            .offset(offset)
        )
        with self._session_factory() as session:
            rows = session.execute(statement).all()
        return tuple(self._to_row(row) for row in rows)

    def count_runs(self, strategy_id: int | None = None, period: str | None = None) -> int:
        statement = self._filtered(
            select(func.count())
            .select_from(BacktestRun)
            .join(StrategyVersion, StrategyVersion.id == BacktestRun.strategy_version_id),
            strategy_id,
            period,
        )
        with self._session_factory() as session:
            return int(session.execute(statement).scalar_one())

    def get_equity_curve(self, backtest_run_id: int) -> tuple[EquityPointRow, ...]:
        statement = (
            select(
                BacktestEquityPoint.trade_date,
                BacktestEquityPoint.portfolio_value,
                BacktestEquityPoint.benchmark_value,
                BacktestEquityPoint.cash,
                BacktestEquityPoint.drawdown,
            )
            .where(BacktestEquityPoint.backtest_run_id == backtest_run_id)
            .order_by(BacktestEquityPoint.trade_date)
        )
        with self._session_factory() as session:
            rows = session.execute(statement).all()
        return tuple(
            EquityPointRow(
                trade_date=row[0],
                portfolio_value=row[1],
                benchmark_value=row[2],
                cash=row[3],
                drawdown=row[4],
            )
            for row in rows
        )

    def list_trades(self, backtest_run_id: int, limit: int, offset: int) -> tuple[TradeRow, ...]:
        statement = (
            select(
                BacktestTrade.id,
                BacktestTrade.backtest_run_id,
                BacktestTrade.trade_date,
                Symbol.symbol,
                BacktestTrade.side,
                BacktestTrade.shares,
                BacktestTrade.price,
                BacktestTrade.cost_total,
                BacktestTrade.cash_after,
                BacktestTrade.position_after,
                BacktestTrade.cost_breakdown,
            )
            .join(Symbol, Symbol.id == BacktestTrade.symbol_id)
            .where(BacktestTrade.backtest_run_id == backtest_run_id)
            .order_by(BacktestTrade.trade_date, BacktestTrade.id)
            .limit(limit)
            .offset(offset)
        )
        with self._session_factory() as session:
            rows = session.execute(statement).all()
        return tuple(
            TradeRow(
                id=row[0],
                backtest_run_id=row[1],
                trade_date=row[2],
                symbol=row[3],
                side=row[4],
                shares=row[5],
                price=row[6],
                cost_total=row[7],
                cash_after=row[8],
                position_after=row[9],
                cost_breakdown=row[10],
            )
            for row in rows
        )

    def count_trades(self, backtest_run_id: int) -> int:
        statement = (
            select(func.count())
            .select_from(BacktestTrade)
            .where(BacktestTrade.backtest_run_id == backtest_run_id)
        )
        with self._session_factory() as session:
            return int(session.execute(statement).scalar_one())

    @staticmethod
    def _run_select() -> Select[*tuple[Any, ...]]:
        """Every read of a run row joins its version, strategy and symbol:
        the three are inner joins on foreign keys, so no run can be lost to
        them, and one projection means the list and the detail can never
        disagree about what a run is called."""
        return (
            select(*_RUN_COLUMNS)
            .join(StrategyVersion, StrategyVersion.id == BacktestRun.strategy_version_id)
            .join(Strategy, Strategy.id == StrategyVersion.strategy_id)
            .join(Symbol, Symbol.id == Strategy.symbol_id)
        )

    @staticmethod
    def _filtered(
        statement: Select[*tuple[Any, ...]], strategy_id: int | None, period: str | None
    ) -> Select[*tuple[Any, ...]]:
        """Both callers join `strategy_versions` themselves, because a filter
        that added the join would add it twice to the row select and a filter
        that assumed it was there turned the count into a cross join."""
        if strategy_id is not None:
            statement = statement.where(StrategyVersion.strategy_id == strategy_id)
        if period is not None:
            statement = statement.where(BacktestRun.period == period)
        return statement

    # --- helpers -----------------------------------------------------------

    @staticmethod
    def _promoted_columns(metrics: PerformanceMetrics) -> dict[str, float]:
        return {key: metrics.value_of(key) for key in PROMOTED_METRIC_KEYS}

    @staticmethod
    def _benchmark_promoted_columns(metrics: PerformanceMetrics) -> dict[str, float]:
        return {
            f"{BENCHMARK_COLUMN_PREFIX}{key}": metrics.value_of(key)
            for key in BENCHMARK_PROMOTED_METRIC_KEYS
        }

    @classmethod
    def _insert_equity(cls, session: Session, backtest_run_id: int, equity: pd.DataFrame) -> None:
        rows = cls._equity_rows(backtest_run_id, equity)
        for batch in cls._batched(rows, EQUITY_INSERT_BATCH_SIZE):
            session.execute(insert(BacktestEquityPoint), batch)

    @staticmethod
    def _equity_rows(backtest_run_id: int, equity: pd.DataFrame) -> list[dict[str, Any]]:
        if equity.empty:
            return []
        frame = (
            equity
            if EQUITY_COLUMN_TRADE_DATE in equity.columns
            else equity.rename_axis(EQUITY_COLUMN_TRADE_DATE).reset_index()
        )
        return [
            {
                "backtest_run_id": backtest_run_id,
                EQUITY_COLUMN_TRADE_DATE: _as_date(row[EQUITY_COLUMN_TRADE_DATE]),
                EQUITY_COLUMN_PORTFOLIO_VALUE: Decimal(str(row[EQUITY_COLUMN_PORTFOLIO_VALUE])),
                EQUITY_COLUMN_BENCHMARK_VALUE: Decimal(str(row[EQUITY_COLUMN_BENCHMARK_VALUE])),
                EQUITY_COLUMN_CASH: Decimal(str(row[EQUITY_COLUMN_CASH])),
                EQUITY_COLUMN_DRAWDOWN: float(row[EQUITY_COLUMN_DRAWDOWN]),
            }
            for _, row in frame.iterrows()
        ]

    @classmethod
    def _insert_trades(
        cls, session: Session, backtest_run_id: int, exchange_id: int, trades: pd.DataFrame
    ) -> None:
        if trades.empty:
            return
        symbol_ids = cls._resolve_symbol_ids(
            session, exchange_id, trades[TRADE_LOG_COLUMN_SYMBOL].unique().tolist()
        )
        has_breakdown = TRADE_COLUMN_COST_BREAKDOWN in trades.columns
        rows = [
            {
                "backtest_run_id": backtest_run_id,
                TRADE_LOG_COLUMN_TRADE_DATE: _as_date(row[TRADE_LOG_COLUMN_TRADE_DATE]),
                "symbol_id": symbol_ids[str(row[TRADE_LOG_COLUMN_SYMBOL])],
                TRADE_LOG_COLUMN_SIDE: str(row[TRADE_LOG_COLUMN_SIDE]),
                TRADE_LOG_COLUMN_SHARES: int(row[TRADE_LOG_COLUMN_SHARES]),
                TRADE_LOG_COLUMN_PRICE: Decimal(str(row[TRADE_LOG_COLUMN_PRICE])),
                TRADE_LOG_COLUMN_COST_TOTAL: Decimal(str(row[TRADE_LOG_COLUMN_COST_TOTAL])),
                TRADE_COLUMN_COST_BREAKDOWN: dict(row[TRADE_COLUMN_COST_BREAKDOWN])
                if has_breakdown
                else {},
                TRADE_LOG_COLUMN_CASH_AFTER: Decimal(str(row[TRADE_LOG_COLUMN_CASH_AFTER])),
                TRADE_LOG_COLUMN_POSITION_AFTER: int(row[TRADE_LOG_COLUMN_POSITION_AFTER]),
            }
            for _, row in trades.iterrows()
        ]
        session.execute(insert(BacktestTrade), rows)

    @staticmethod
    def _resolve_symbol_ids(
        session: Session, exchange_id: int, symbols: list[Any]
    ) -> Mapping[str, int]:
        names = [str(symbol) for symbol in symbols]
        statement = select(Symbol.symbol, Symbol.id).where(
            Symbol.exchange_id == exchange_id, Symbol.symbol.in_(names)
        )
        resolved: Mapping[str, int] = dict(session.execute(statement).all())
        missing = [name for name in names if name not in resolved]
        if missing:
            raise UnknownSymbolError(details={"symbols": missing, "exchange_id": exchange_id})
        return resolved

    @staticmethod
    def _batched(rows: list[dict[str, Any]], size: int) -> Iterator[list[dict[str, Any]]]:
        for start in range(0, len(rows), size):
            yield rows[start : start + size]

    @staticmethod
    def _to_row(row: Sequence[Any]) -> BacktestRunRow:
        (
            backtest_run_id,
            run_group_id,
            strategy_version_id,
            trained_model_id,
            job_id,
            period,
            start_date,
            end_date,
            starting_capital,
            exchange_id,
            timeframe,
            cost_model_key,
            cost_model_config,
            impact_model_key,
            position_sizer_key,
            benchmark_policy_key,
            seed,
            simulation_config,
            metrics,
            benchmark_metrics,
            trade_count,
            total_cost,
            created_at,
            strategy_id,
            strategy_name,
            strategy_kind,
            version_number,
            symbol,
        ) = row
        return BacktestRunRow(
            strategy_id=strategy_id,
            strategy_name=strategy_name,
            strategy_kind=strategy_kind,
            version_number=version_number,
            symbol=symbol,
            run_group_id=run_group_id,
            strategy_version_id=strategy_version_id,
            period=period,
            start_date=start_date,
            end_date=end_date,
            starting_capital=starting_capital,
            exchange_id=exchange_id,
            timeframe=timeframe,
            cost_model_key=cost_model_key,
            cost_model_config=cost_model_config,
            impact_model_key=impact_model_key,
            position_sizer_key=position_sizer_key,
            benchmark_policy_key=benchmark_policy_key,
            seed=seed,
            trained_model_id=trained_model_id,
            job_id=job_id,
            id=backtest_run_id,
            created_at=created_at,
            simulation_config=simulation_config,
            metrics=metrics,
            benchmark_metrics=benchmark_metrics,
            trade_count=trade_count,
            total_cost=total_cost,
        )
