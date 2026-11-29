"""S-6.13: the per-bar cash and holdings walk, its two rejection guards and
the ML4T parity case (AC-sim-1 to AC-sim-5, AC-short-2)."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pandas as pd
import pytest

from app.constants.simulation import (
    DEFAULT_FIXED_SHARES,
    DEFAULT_IMPACT_FRACTION,
    FLAT_COMMISSION_ML4T,
    FLAT_IMPACT_ML4T,
    TRADE_LOG_COLUMN_COST_TOTAL,
    TRADE_LOG_COLUMN_SIDE,
    TRADE_LOG_COLUMNS,
    TRADE_SIDE_BUY,
    TRADE_SIDE_SELL,
)
from app.domain.simulation.cost_model import CostModel
from app.domain.simulation.flat_commission_cost_model import FlatCommissionCostModel
from app.domain.simulation.india_equity_cost_model import IndiaEquityCostModel
from app.domain.simulation.portfolio_simulator import PortfolioSimulator
from app.domain.simulation.proportional_impact_model import ProportionalImpactModel
from app.exceptions.insufficient_cash_error import InsufficientCashError
from app.exceptions.short_not_allowed_error import ShortNotAllowedError
from app.exceptions.trade_price_missing_error import TradePriceMissingError
from app.models.api.india_cost_rates import DEFAULT_INDIA_COST_RATES

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
SYMBOL = "RELIANCE"
PARITY_SYMBOL = "JPM"
EXCHANGE_KEYS = ("NSE",)
NO_MONEY = Decimal("0")
STARTING_CAPITAL = Decimal("100000")
ENTRY_PRICE = 100.0
EXIT_PRICE = 110.0
SHARES = 100
EXPECTED_GAIN = 1000.0
VALUE_TOLERANCE = 1e-6
PARITY_DECIMALS = 6


def zero_cost_model() -> CostModel:
    return FlatCommissionCostModel(NO_MONEY, ProportionalImpactModel(NO_MONEY), EXCHANGE_KEYS)


def india_cost_model() -> CostModel:
    return IndiaEquityCostModel(
        DEFAULT_INDIA_COST_RATES,
        ProportionalImpactModel(DEFAULT_IMPACT_FRACTION),
        EXCHANGE_KEYS,
    )


def frames(
    deltas: list[int], closes: list[float], symbol: str = SYMBOL
) -> tuple[pd.DataFrame, pd.DataFrame]:
    index = pd.bdate_range("2024-01-01", periods=len(closes))
    return (
        pd.DataFrame({symbol: deltas}, index=index, dtype=int),
        pd.DataFrame({symbol: closes}, index=index, dtype=float),
    )


def test_one_buy_held_to_a_higher_close_gains_the_price_difference() -> None:
    """AC-sim-1."""
    trades, prices = frames([0, SHARES, 0], [ENTRY_PRICE, ENTRY_PRICE, EXIT_PRICE])
    result = PortfolioSimulator(zero_cost_model(), allow_short=False).simulate(
        trades, prices, STARTING_CAPITAL
    )
    assert result.portfolio_value.iloc[-1] == pytest.approx(
        float(STARTING_CAPITAL) + EXPECTED_GAIN, abs=VALUE_TOLERANCE
    )
    assert result.trade_count == 1
    assert result.total_cost == NO_MONEY


def test_a_buy_then_a_sell_accumulates_both_itemized_totals() -> None:
    """AC-sim-2."""
    model = india_cost_model()
    trades, prices = frames([0, SHARES, -SHARES], [ENTRY_PRICE, ENTRY_PRICE, EXIT_PRICE])
    result = PortfolioSimulator(model, allow_short=False).simulate(trades, prices, STARTING_CAPITAL)
    cost_buy = model.charge(TRADE_SIDE_BUY, SHARES, ENTRY_PRICE)
    cost_sell = model.charge(TRADE_SIDE_SELL, SHARES, EXIT_PRICE)
    assert result.total_cost == cost_buy.total + cost_sell.total
    assert len(result.trade_log) == 2
    assert list(result.trade_log.columns) == list(TRADE_LOG_COLUMNS)
    assert list(result.trade_log[TRADE_LOG_COLUMN_SIDE]) == [TRADE_SIDE_BUY, TRADE_SIDE_SELL]
    assert list(result.trade_log[TRADE_LOG_COLUMN_COST_TOTAL]) == [
        cost_buy.total,
        cost_sell.total,
    ]


def test_a_buy_that_overruns_cash_by_a_paisa_is_rejected() -> None:
    """AC-sim-3."""
    trades, prices = frames([0, SHARES, 0], [ENTRY_PRICE, ENTRY_PRICE, ENTRY_PRICE])
    capital = Decimal(SHARES) * Decimal(str(ENTRY_PRICE)) - Decimal("0.01")
    with pytest.raises(InsufficientCashError) as raised:
        PortfolioSimulator(zero_cost_model(), allow_short=False).simulate(trades, prices, capital)
    assert raised.value.error_code == "ERR_INSUFFICIENT_CASH"


def test_negative_cash_is_allowed_when_the_run_opted_into_it() -> None:
    trades, prices = frames([0, SHARES, 0], [ENTRY_PRICE, ENTRY_PRICE, ENTRY_PRICE])
    capital = Decimal("1")
    result = PortfolioSimulator(
        zero_cost_model(), allow_short=False, allow_negative_cash=True
    ).simulate(trades, prices, capital)
    assert result.cash.iloc[-1] < 0
    assert result.trade_count == 1


def test_an_all_zero_trade_frame_charges_nothing_and_holds_the_value_flat() -> None:
    """AC-sim-4."""
    trades, prices = frames([0, 0, 0], [ENTRY_PRICE, EXIT_PRICE, ENTRY_PRICE])
    result = PortfolioSimulator(india_cost_model(), allow_short=False).simulate(
        trades, prices, STARTING_CAPITAL
    )
    assert result.trade_count == 0
    assert result.total_cost == NO_MONEY
    assert result.portfolio_value.nunique() == 1
    assert result.trade_log.empty


def test_a_delta_that_would_drive_the_position_negative_is_rejected() -> None:
    """AC-short-2."""
    trades, prices = frames([0, -SHARES, 0], [ENTRY_PRICE, ENTRY_PRICE, ENTRY_PRICE])
    with pytest.raises(ShortNotAllowedError) as raised:
        PortfolioSimulator(zero_cost_model(), allow_short=False).simulate(
            trades, prices, STARTING_CAPITAL
        )
    assert raised.value.error_code == "ERR_SHORT_NOT_ALLOWED"


def test_a_short_is_simulated_when_the_run_allows_it() -> None:
    trades, prices = frames([0, -SHARES, 0], [ENTRY_PRICE, ENTRY_PRICE, EXIT_PRICE])
    result = PortfolioSimulator(zero_cost_model(), allow_short=True).simulate(
        trades, prices, STARTING_CAPITAL
    )
    assert result.holdings[SYMBOL].iloc[-1] == -SHARES
    assert result.portfolio_value.iloc[-1] == pytest.approx(
        float(STARTING_CAPITAL) - EXPECTED_GAIN, abs=VALUE_TOLERANCE
    )


def test_a_rejection_aborts_the_run_rather_than_skipping_the_order() -> None:
    """The second order would be affordable; the run must still abort on the
    first, because a skipped order would describe a strategy nobody defined."""
    trades, prices = frames(
        [0, SHARES, -SHARES, 0], [ENTRY_PRICE, ENTRY_PRICE, ENTRY_PRICE, ENTRY_PRICE]
    )
    with pytest.raises(InsufficientCashError):
        PortfolioSimulator(zero_cost_model(), allow_short=False).simulate(
            trades, prices, Decimal("10")
        )


def test_a_trade_on_a_date_absent_from_the_price_frame_is_rejected() -> None:
    trades, prices = frames([0, SHARES, 0], [ENTRY_PRICE, ENTRY_PRICE, ENTRY_PRICE])
    with pytest.raises(TradePriceMissingError) as raised:
        PortfolioSimulator(zero_cost_model(), allow_short=False).simulate(
            trades, prices.drop(index=prices.index[1]), STARTING_CAPITAL
        )
    assert raised.value.error_code == "ERR_TRADE_PRICE_MISSING"


def test_the_simulator_reproduces_the_recorded_ml4t_portfolio_values() -> None:
    """AC-sim-5: FlatCommissionCostModel(9.95, 0.005) over the committed ML4T
    order set must match the recorded compute_portvals series to 6 decimals."""
    trades = pd.read_csv(
        FIXTURES / "ml4t_parity_trades.csv", index_col="date", parse_dates=["date"]
    )
    prices = pd.read_csv(
        FIXTURES / "ml4t_parity_prices.csv", index_col="date", parse_dates=["date"]
    )
    recorded = pd.read_csv(
        FIXTURES / "ml4t_parity_portvals.csv", index_col="date", parse_dates=["date"]
    )["value"]
    model = FlatCommissionCostModel(
        FLAT_COMMISSION_ML4T, ProportionalImpactModel(FLAT_IMPACT_ML4T), EXCHANGE_KEYS
    )
    result = PortfolioSimulator(model, allow_short=False).simulate(trades, prices, STARTING_CAPITAL)
    pd.testing.assert_series_equal(
        result.portfolio_value.round(PARITY_DECIMALS),
        recorded.round(PARITY_DECIMALS),
        check_names=False,
    )
    assert result.trade_count == 5
    assert result.holdings[PARITY_SYMBOL].max() == DEFAULT_FIXED_SHARES
