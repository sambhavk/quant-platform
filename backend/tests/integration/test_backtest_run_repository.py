"""PostgresBacktestRunRepository against a real database (S-6.16.3, S-7.7,
S-7.8).

The two load-bearing claims are tested here rather than reasoned about: one
transaction per period, proved by a failing trade log leaving no run row at
all, and the promoted metric columns being projections of the metrics document
written in the same statement.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from datetime import date
from decimal import Decimal

import pandas as pd
import pytest
from sqlalchemy import Engine, func, select, text
from sqlalchemy.orm import Session, sessionmaker

from app.constants.market import ORDERED_PERIODS, PERIOD_TEST, TIMEFRAME_DAILY
from app.constants.metrics import METRIC_KEY_TRADE_COUNT
from app.constants.simulation import (
    DEFAULT_BENCHMARK_POLICY_KEY,
    DEFAULT_IMPACT_MODEL_KEY,
    DEFAULT_POSITION_SIZER_KEY,
    EQUITY_INSERT_BATCH_SIZE,
    PROMOTED_METRIC_KEYS,
    TRADE_LOG_COLUMNS,
    TRADE_SIDE_BUY,
)
from app.constants.strategies import STRATEGY_KIND_ML
from app.domain.exchanges.nse_exchange_adapter import NseExchangeAdapter
from app.domain.metrics.performance_metrics import PerformanceMetrics
from app.exceptions.run_not_found_error import RunNotFoundError
from app.exceptions.unknown_symbol_error import UnknownSymbolError
from app.models.api.backtest_run_row import BacktestRunRow
from app.models.api.period_outcome import PeriodOutcome
from app.models.api.strategy_summary import StrategySummary
from app.models.api.strategy_version_summary import StrategyVersionSummary
from app.models.orm.backtest_equity_point import BacktestEquityPoint
from app.models.orm.backtest_run import BacktestRun
from app.models.orm.backtest_trade import BacktestTrade
from app.repositories.postgres_backtest_run_repository import PostgresBacktestRunRepository
from app.repositories.postgres_strategy_repository import PostgresStrategyRepository
from tests.conftest import SEEDED_SYMBOL
from tests.integration.test_strategy_repository import delete_strategy_graph

SEED = 11
MISSING_ID = 10_000_000
START_DATE = date(2023, 1, 2)
END_DATE = date(2023, 12, 29)
STARTING_CAPITAL = Decimal("100000.00")
COST_MODEL_KEY = "flat_ml4t"
COST_MODEL_CONFIG = {"commission": "9.95"}
METRIC_VALUE = 0.5
BENCHMARK_METRIC_VALUE = 0.25
TRADE_COUNT = 2
TOTAL_COST = Decimal("19.9000")
EQUITY_POINT_COUNT = EQUITY_INSERT_BATCH_SIZE + 1
PORTFOLIO_VALUE = Decimal("100500.0000")
BENCHMARK_VALUE = Decimal("100100.0000")
CASH_VALUE = Decimal("500.0000")
DRAWDOWN = 0.01
TRADE_PRICE = Decimal("2450.500000")
TRADE_SHARES = 10
TRADE_COST_TOTAL = Decimal("9.9500")
CASH_AFTER = Decimal("75000.0000")
POSITION_AFTER = 10
UNKNOWN_SYMBOL = "NOT_LISTED"
EXPECTED_TRADE_ROWS = 1
NO_ROWS = 0


@pytest.fixture
def strategy_symbol(migrated_engine: Engine, seeded_symbol: int) -> Iterator[int]:
    delete_strategy_graph(migrated_engine)
    yield seeded_symbol
    delete_strategy_graph(migrated_engine)


@pytest.fixture
def repository(session_factory: sessionmaker[Session]) -> PostgresBacktestRunRepository:
    return PostgresBacktestRunRepository(session_factory)


@pytest.fixture
def exchange_id(migrated_engine: Engine, exchange_adapter: NseExchangeAdapter) -> int:
    with migrated_engine.begin() as connection:
        return int(
            connection.execute(
                text("SELECT id FROM exchanges WHERE key = :key"), {"key": exchange_adapter.key}
            ).scalar_one()
        )


@pytest.fixture
def strategy_version_id(session_factory: sessionmaker[Session], strategy_symbol: int) -> int:
    created = PostgresStrategyRepository(session_factory).create_with_first_version(
        StrategySummary(name="Run owner", kind=STRATEGY_KIND_ML, symbol_id=strategy_symbol),
        StrategyVersionSummary(config={}, resolved_parameters={}, seed=SEED),
    )
    version_id = created.versions[0].id
    assert version_id is not None
    return version_id


def metrics_of(value: float) -> PerformanceMetrics:
    return PerformanceMetrics(
        values=dict.fromkeys(PROMOTED_METRIC_KEYS, value)
        | {METRIC_KEY_TRADE_COUNT: float(TRADE_COUNT)}
    )


def equity_frame(point_count: int) -> pd.DataFrame:
    dates = pd.date_range(START_DATE, periods=point_count, freq="D")
    return pd.DataFrame(
        {
            "trade_date": dates,
            "portfolio_value": [PORTFOLIO_VALUE] * point_count,
            "benchmark_value": [BENCHMARK_VALUE] * point_count,
            "cash": [CASH_VALUE] * point_count,
            "drawdown": [DRAWDOWN] * point_count,
        }
    )


def trade_frame(symbol: str = SEEDED_SYMBOL) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "trade_date": START_DATE,
                "symbol": symbol,
                "side": TRADE_SIDE_BUY,
                "shares": TRADE_SHARES,
                "price": TRADE_PRICE,
                "cost_total": TRADE_COST_TOTAL,
                "cash_after": CASH_AFTER,
                "position_after": POSITION_AFTER,
            }
        ],
        columns=list(TRADE_LOG_COLUMNS),
    )


def header_of(
    strategy_version_id: int, exchange_id: int, run_group_id: uuid.UUID, period: str = PERIOD_TEST
) -> BacktestRunRow:
    return BacktestRunRow(
        run_group_id=run_group_id,
        strategy_version_id=strategy_version_id,
        period=period,
        start_date=START_DATE,
        end_date=END_DATE,
        starting_capital=STARTING_CAPITAL,
        exchange_id=exchange_id,
        timeframe=TIMEFRAME_DAILY,
        cost_model_key=COST_MODEL_KEY,
        cost_model_config=COST_MODEL_CONFIG,
        impact_model_key=DEFAULT_IMPACT_MODEL_KEY,
        position_sizer_key=DEFAULT_POSITION_SIZER_KEY,
        benchmark_policy_key=DEFAULT_BENCHMARK_POLICY_KEY,
        seed=SEED,
    )


def outcome_of(
    period: str = PERIOD_TEST,
    point_count: int = EQUITY_POINT_COUNT,
    symbol: str = SEEDED_SYMBOL,
) -> PeriodOutcome:
    return PeriodOutcome(
        period=period,
        start_date=START_DATE,
        end_date=END_DATE,
        metrics=metrics_of(METRIC_VALUE),
        benchmark_metrics=metrics_of(BENCHMARK_METRIC_VALUE),
        equity=equity_frame(point_count),
        trades=trade_frame(symbol),
        trade_count=TRADE_COUNT,
        total_cost=TOTAL_COST,
    )


def test_save_period_writes_the_run_its_equity_and_its_trades_in_one_transaction(
    repository: PostgresBacktestRunRepository,
    session_factory: sessionmaker[Session],
    strategy_version_id: int,
    exchange_id: int,
) -> None:
    run_group_id = uuid.uuid4()

    backtest_run_id = repository.save_period(
        header_of(strategy_version_id, exchange_id, run_group_id), outcome_of()
    )

    with session_factory() as session:
        equity_points = session.execute(
            select(func.count())
            .select_from(BacktestEquityPoint)
            .where(BacktestEquityPoint.backtest_run_id == backtest_run_id)
        ).scalar_one()
        trades = session.execute(
            select(func.count())
            .select_from(BacktestTrade)
            .where(BacktestTrade.backtest_run_id == backtest_run_id)
        ).scalar_one()
    assert equity_points == EQUITY_POINT_COUNT
    assert equity_points > EQUITY_INSERT_BATCH_SIZE
    assert trades == EXPECTED_TRADE_ROWS

    stored = repository.get(backtest_run_id)
    assert stored.trade_count == TRADE_COUNT
    assert stored.total_cost == TOTAL_COST
    assert stored.metrics[PROMOTED_METRIC_KEYS[0]] == METRIC_VALUE


def test_the_promoted_columns_agree_with_the_metrics_document(
    repository: PostgresBacktestRunRepository,
    session_factory: sessionmaker[Session],
    strategy_version_id: int,
    exchange_id: int,
) -> None:
    """A row whose sharpe_ratio column disagrees with metrics['sharpe_ratio']
    is the defect S-7.7 names; the columns are derived from the document."""
    backtest_run_id = repository.save_period(
        header_of(strategy_version_id, exchange_id, uuid.uuid4()), outcome_of(point_count=1)
    )

    with session_factory() as session:
        row = session.execute(
            select(
                BacktestRun.metrics,
                BacktestRun.benchmark_metrics,
                *[BacktestRun.__table__.c[key] for key in PROMOTED_METRIC_KEYS],
            ).where(BacktestRun.id == backtest_run_id)
        ).one()
    metrics, benchmark_metrics, *promoted = row
    assert list(promoted) == [metrics[key] for key in PROMOTED_METRIC_KEYS]
    assert benchmark_metrics[PROMOTED_METRIC_KEYS[0]] == BENCHMARK_METRIC_VALUE


def test_save_period_writes_nothing_when_the_trade_log_cannot_be_resolved(
    repository: PostgresBacktestRunRepository,
    session_factory: sessionmaker[Session],
    strategy_version_id: int,
    exchange_id: int,
) -> None:
    run_group_id = uuid.uuid4()

    with pytest.raises(UnknownSymbolError):
        repository.save_period(
            header_of(strategy_version_id, exchange_id, run_group_id),
            outcome_of(point_count=1, symbol=UNKNOWN_SYMBOL),
        )

    assert repository.list_by_group(run_group_id) == ()
    with session_factory() as session:
        equity_points = session.execute(
            select(func.count()).select_from(BacktestEquityPoint)
        ).scalar_one()
    assert equity_points == NO_ROWS


def test_get_raises_for_an_unknown_run(repository: PostgresBacktestRunRepository) -> None:
    with pytest.raises(RunNotFoundError):
        repository.get(MISSING_ID)


def test_list_by_group_returns_the_periods_in_ordered_periods_order(
    repository: PostgresBacktestRunRepository,
    strategy_version_id: int,
    exchange_id: int,
) -> None:
    run_group_id = uuid.uuid4()
    for period in reversed(ORDERED_PERIODS):
        repository.save_period(
            header_of(strategy_version_id, exchange_id, run_group_id, period),
            outcome_of(period=period, point_count=1),
        )

    rows = repository.list_by_group(run_group_id)

    assert [row.period for row in rows] == list(ORDERED_PERIODS)
