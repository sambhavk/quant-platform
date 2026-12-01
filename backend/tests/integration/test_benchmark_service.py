"""S-6.15 against a real Postgres: the NIFTY 50 buy-and-hold comparison every
run is measured against (AC-bench-1)."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date
from decimal import Decimal

import pandas as pd
import pytest
from sqlalchemy import Engine, text

from app.constants.market import VENDOR_KEY_YFINANCE
from app.constants.simulation import (
    BENCHMARK_CAPITAL_FRACTION,
    BENCHMARK_POLICY_KEY_BUY_AND_HOLD,
    DEFAULT_IMPACT_FRACTION,
    TRADE_LOG_COLUMN_TRADE_DATE,
)
from app.constants.strategies import POSITION_LONG as LONG_POSITION
from app.domain.exchanges.nse_exchange_adapter import NseExchangeAdapter
from app.domain.simulation.benchmark_policy_registry import BenchmarkPolicyRegistry
from app.domain.simulation.builtin_benchmark_policies import register_builtin_benchmark_policies
from app.domain.simulation.fixed_capital_fraction_sizer import FixedCapitalFractionSizer
from app.domain.simulation.flat_commission_cost_model import FlatCommissionCostModel
from app.domain.simulation.india_equity_cost_model import IndiaEquityCostModel
from app.domain.simulation.portfolio_simulator import PortfolioSimulator
from app.domain.simulation.proportional_impact_model import ProportionalImpactModel
from app.exceptions.missing_bar_data_error import MissingBarDataError
from app.exceptions.unknown_benchmark_policy_error import UnknownBenchmarkPolicyError
from app.models.api.india_cost_rates import DEFAULT_INDIA_COST_RATES
from app.repositories.postgres_daily_bar_repository import PostgresDailyBarRepository
from app.services.benchmark_service import BenchmarkService
from app.services.null_bar_coverage import NullBarCoverage
from tests.support.session_seeding import seed_sessions

pytestmark = pytest.mark.integration

BENCHMARK_SYMBOL = "^NSEI"
BENCHMARK_VENDOR_SYMBOL = "^NSEI"
SESSION_COUNT = 100
STARTING_CAPITAL = Decimal("1000000")
UNSEEDED_START = date(2010, 1, 1)
UNSEEDED_END = date(2010, 6, 1)
NO_MONEY = Decimal("0")
EXCHANGE_KEYS = ("NSE",)


@pytest.fixture
def benchmark_symbol_id(
    migrated_engine: Engine, clean_market_data: None, exchange_adapter: NseExchangeAdapter
) -> int:
    """The benchmark instrument needs a symbol row of its own: conftest's
    seeded_symbol is the traded equity, not the index."""
    with migrated_engine.begin() as connection:
        exchange_id = connection.execute(
            text("SELECT id FROM exchanges WHERE key = :key"), {"key": exchange_adapter.key}
        ).scalar_one()
        return int(
            connection.execute(
                text(
                    "INSERT INTO symbols (symbol, vendor_symbol, exchange_id, vendor_key) "
                    "VALUES (:symbol, :vendor_symbol, :exchange_id, :vendor_key) RETURNING id"
                ),
                {
                    "symbol": BENCHMARK_SYMBOL,
                    "vendor_symbol": BENCHMARK_VENDOR_SYMBOL,
                    "exchange_id": exchange_id,
                    "vendor_key": VENDOR_KEY_YFINANCE,
                },
            ).scalar_one()
        )


@pytest.fixture
def trading_dates(
    bar_repository: PostgresDailyBarRepository, benchmark_symbol_id: int
) -> Iterator[list[date]]:
    _, sessions = seed_sessions(bar_repository, benchmark_symbol_id, SESSION_COUNT)
    yield sessions


@pytest.fixture
def benchmark_service(
    bar_repository: PostgresDailyBarRepository, exchange_adapter: NseExchangeAdapter
) -> BenchmarkService:
    registry = BenchmarkPolicyRegistry()
    register_builtin_benchmark_policies(registry)
    policy = registry.get(BENCHMARK_POLICY_KEY_BUY_AND_HOLD).factory(
        sizer=FixedCapitalFractionSizer(BENCHMARK_CAPITAL_FRACTION)
    )
    return BenchmarkService(bar_repository, policy, exchange_adapter, NullBarCoverage())


def costless_simulator() -> PortfolioSimulator:
    """BENCHMARK_CAPITAL_FRACTION is 1.0, so a fully invested benchmark leaves
    no cash for a charge; the costless model is the ML4T benchmark
    convention and keeps this case about the policy."""
    return PortfolioSimulator(
        FlatCommissionCostModel(NO_MONEY, ProportionalImpactModel(NO_MONEY), EXCHANGE_KEYS),
        allow_short=False,
    )


def costed_simulator(allow_negative_cash: bool) -> PortfolioSimulator:
    return PortfolioSimulator(
        IndiaEquityCostModel(
            DEFAULT_INDIA_COST_RATES,
            ProportionalImpactModel(DEFAULT_IMPACT_FRACTION),
            EXCHANGE_KEYS,
        ),
        allow_short=False,
        allow_negative_cash=allow_negative_cash,
    )


def test_the_benchmark_buys_the_index_once_and_never_trades_again(
    benchmark_service: BenchmarkService, trading_dates: list[date]
) -> None:
    """AC-bench-1."""
    result = benchmark_service.simulate_benchmark(
        trading_dates, STARTING_CAPITAL, costless_simulator()
    )
    assert result.trade_count == 1
    assert len(result.portfolio_value) == SESSION_COUNT
    holdings = result.holdings[BENCHMARK_SYMBOL]
    assert holdings.iloc[0] > 0
    assert holdings.nunique() == 1
    assert result.trade_log.iloc[0][TRADE_LOG_COLUMN_TRADE_DATE] == pd.Timestamp(trading_dates[0])


def test_the_trade_frame_names_the_exchange_benchmark_rather_than_the_traded_symbol(
    benchmark_service: BenchmarkService, trading_dates: list[date]
) -> None:
    trades = benchmark_service.build_benchmark_trades(trading_dates, STARTING_CAPITAL)
    assert list(trades.columns) == [BENCHMARK_SYMBOL]
    assert len(trades) == SESSION_COUNT
    assert int(trades.iloc[0][BENCHMARK_SYMBOL]) > 0
    assert int(trades.iloc[1:][BENCHMARK_SYMBOL].abs().sum()) == 0


def test_the_whole_share_quantity_is_what_the_benchmark_capital_affords(
    benchmark_service: BenchmarkService,
    bar_repository: PostgresDailyBarRepository,
    trading_dates: list[date],
) -> None:
    closes = bar_repository.get_close_series(BENCHMARK_SYMBOL, trading_dates[0], trading_dates[-1])
    first_close = float(closes.iloc[0])
    expected = FixedCapitalFractionSizer(BENCHMARK_CAPITAL_FRACTION).shares_for_position(
        LONG_POSITION, first_close, STARTING_CAPITAL
    )

    trades = benchmark_service.build_benchmark_trades(trading_dates, STARTING_CAPITAL)

    assert int(trades.iloc[0][BENCHMARK_SYMBOL]) == expected
    assert Decimal(expected) * Decimal(str(first_close)) < STARTING_CAPITAL, (
        "the benchmark must leave room for its own buy-side charges"
    )


def test_a_window_with_no_benchmark_bars_is_a_hard_failure(
    benchmark_service: BenchmarkService, benchmark_symbol_id: int
) -> None:
    unseeded = [UNSEEDED_START, UNSEEDED_END]
    with pytest.raises(MissingBarDataError) as raised:
        benchmark_service.build_benchmark_trades(unseeded, STARTING_CAPITAL)
    assert raised.value.error_code == "ERR_NO_BAR_DATA"


def test_an_empty_trading_calendar_is_a_hard_failure(
    benchmark_service: BenchmarkService,
) -> None:
    with pytest.raises(MissingBarDataError) as raised:
        benchmark_service.build_benchmark_trades([], STARTING_CAPITAL)
    assert raised.value.error_code == "ERR_NO_BAR_DATA"


def test_an_unregistered_benchmark_policy_key_is_rejected() -> None:
    registry = BenchmarkPolicyRegistry()
    register_builtin_benchmark_policies(registry)
    assert {definition.key for definition in registry.all()} == {BENCHMARK_POLICY_KEY_BUY_AND_HOLD}
    with pytest.raises(UnknownBenchmarkPolicyError) as raised:
        registry.get("no_such_policy")
    assert raised.value.error_code == "ERR_UNKNOWN_BENCHMARK_POLICY"


def test_the_benchmark_pays_its_charges_out_of_the_reserved_cash(
    benchmark_service: BenchmarkService, trading_dates: list[date]
) -> None:
    """A benchmark invested to the last rupee has nothing left to pay its own
    statutory charges with, and would need the negative-cash opt-in to run at
    all. BENCHMARK_CAPITAL_FRACTION reserves that room, so the comparison runs
    under the same guard as the strategy: no implicit margin."""
    result = benchmark_service.simulate_benchmark(
        trading_dates, STARTING_CAPITAL, costed_simulator(allow_negative_cash=False)
    )

    assert result.trade_count == 1
    assert result.total_cost > NO_MONEY
    assert (result.cash >= NO_MONEY).all()
