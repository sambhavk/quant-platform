"""Position sizing at the bar the order is placed on, the execution delay, and
the error classes a sizing rule raises.

The share count is no longer frozen at the first bar of the window, so these
cases run the sizing rule through the simulator that owns the cash ledger:
what an account can afford is a property of the walk, not of a frame that
could be built before it.
"""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pandas as pd
import pytest

from app.constants.simulation import (
    DEFAULT_FIXED_SHARES,
    DEFAULT_IMPACT_FRACTION,
    FLAT_COMMISSION_DEFAULT,
    FLAT_IMPACT_DEFAULT,
    POSITION_SIZER_KEY_FIXED_CAPITAL_FRACTION,
    POSITION_SIZER_KEY_FIXED_SHARES,
)
from app.domain.indicators.parameter_spec import ParameterSpec
from app.domain.simulation.builtin_position_sizers import register_builtin_position_sizers
from app.domain.simulation.cost_model import CostModel
from app.domain.simulation.fixed_capital_fraction_sizer import FixedCapitalFractionSizer
from app.domain.simulation.fixed_share_sizer import FixedShareSizer
from app.domain.simulation.flat_commission_cost_model import FlatCommissionCostModel
from app.domain.simulation.india_equity_cost_model import IndiaEquityCostModel
from app.domain.simulation.portfolio_simulator import PortfolioSimulator
from app.domain.simulation.position_sizer import PositionSizer
from app.domain.simulation.position_sizer_registry import PositionSizerRegistry
from app.domain.simulation.proportional_impact_model import ProportionalImpactModel
from app.domain.simulation.sized_order_source_builder import SizedOrderSourceBuilder
from app.exceptions.non_integral_trade_error import NonIntegralTradeError
from app.exceptions.unknown_position_sizer_error import UnknownPositionSizerError
from app.exceptions.zero_position_size_error import ZeroPositionSizeError
from app.models.api.india_cost_rates import DEFAULT_INDIA_COST_RATES
from app.models.api.simulation_result import SimulationResult

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
SYMBOL = "RELIANCE"
PARITY_SYMBOL = "JPM"
EXCHANGE_KEYS = ("NSE",)
BARS = 20
FLAT_PRICE = 100.0
PRICE_STEP = 20.0
CAPITAL = Decimal("100000")
NO_MONEY = Decimal("0")
WHOLE_CAPITAL_FRACTION = Decimal("1.0")
# The fraction the platform now defaults to. It was 0.50 only because a share
# count priced at the first bar had to leave room for a price that had moved
# by the time the order was placed.
HIGH_CAPITAL_FRACTION = Decimal("0.95")
CHOSEN_ROUND_LOT = 100
SIGNAL_BAR = 10
EXECUTION_BAR = 11
ENTRY_SIGNAL_BAR = 2
ENTRY_EXECUTION_BAR = 3
LATE_SIGNAL_BAR = 15
LATE_EXECUTION_BAR = 16
LONG_POSITION = 1
SHORT_POSITION = -1
FLAT_POSITION = 0
ONE_TRADE = 1
FIRST_ENTRY_SHARES = 1000
SECOND_ENTRY_SHARES = 1500


def session_index(bar_count: int) -> pd.DatetimeIndex:
    return pd.bdate_range("2024-01-01", periods=bar_count)


def close_path(closes: list[float]) -> pd.Series:
    return pd.Series(closes, index=session_index(len(closes)), dtype=float, name=SYMBOL)


def flat_prices(bar_count: int = BARS) -> pd.Series:
    return close_path([FLAT_PRICE] * bar_count)


def rising_prices(bar_count: int = BARS, step: float = PRICE_STEP) -> pd.Series:
    return close_path([FLAT_PRICE + step * bar for bar in range(bar_count)])


def close_at(closes: pd.Series, bar: int) -> float:
    """The one place a close leaves pandas as a float, so a case reads the
    bar it means rather than repeating the conversion."""
    return float(closes.iloc[bar])


def positions_entering_at(bar: int, bar_count: int = BARS) -> pd.Series:
    values = [FLAT_POSITION] * bar_count
    for later in range(bar, bar_count):
        values[later] = LONG_POSITION
    return pd.Series(values, index=session_index(bar_count), dtype=int)


def positions(states: list[int]) -> pd.Series:
    return pd.Series(states, index=session_index(len(states)), dtype=int)


def zero_cost_model() -> CostModel:
    return FlatCommissionCostModel(NO_MONEY, ProportionalImpactModel(NO_MONEY), EXCHANGE_KEYS)


def india_cost_model() -> CostModel:
    return IndiaEquityCostModel(
        DEFAULT_INDIA_COST_RATES,
        ProportionalImpactModel(DEFAULT_IMPACT_FRACTION),
        EXCHANGE_KEYS,
    )


def simulate(
    target_positions: pd.Series,
    prices: pd.Series,
    sizer: PositionSizer,
    capital: Decimal = CAPITAL,
    cost_model: CostModel | None = None,
    symbol: str = SYMBOL,
    allow_short: bool = True,
) -> SimulationResult:
    """The whole sizing path: the execution delay, the per-bar target, the
    affordability clamp and the one cash ledger that judges all of it."""
    model = cost_model if cost_model is not None else zero_cost_model()
    orders = SizedOrderSourceBuilder(sizer, model).build(symbol, target_positions)
    return PortfolioSimulator(model, allow_short=allow_short).simulate_orders(
        orders, prices.to_frame(name=symbol), capital
    )


def executed_deltas(result: SimulationResult, symbol: str = SYMBOL) -> pd.Series:
    """The signed share delta per bar, read back from the holdings the walk
    recorded: the frame the trade builder used to return up front."""
    held = result.holdings[symbol]
    return held.diff().fillna(held.iloc[0]).astype(int)


class ScriptedSizer(PositionSizer):
    """A sizer returning whatever the case needs, including a non-integral
    count no shipped member can produce."""

    def __init__(self, shares: float) -> None:
        self._shares = shares

    @property
    def key(self) -> str:
        return "scripted"

    @property
    def parameters(self) -> tuple[ParameterSpec, ...]:
        return ()

    def shares_for_position(self, position: int, price: float, capital: Decimal) -> int:
        return self._shares * position  # type: ignore[return-value]


def test_fixed_share_sizer_returns_the_signed_constant_count() -> None:
    sizer = FixedShareSizer(DEFAULT_FIXED_SHARES)
    assert sizer.key == POSITION_SIZER_KEY_FIXED_SHARES
    assert sizer.shares_for_position(LONG_POSITION, FLAT_PRICE, CAPITAL) == DEFAULT_FIXED_SHARES
    assert sizer.shares_for_position(SHORT_POSITION, FLAT_PRICE, CAPITAL) == -DEFAULT_FIXED_SHARES
    assert sizer.shares_for_position(FLAT_POSITION, FLAT_PRICE, CAPITAL) == 0


def test_fixed_capital_fraction_sizer_rounds_down_to_a_whole_round_lot() -> None:
    sizer = FixedCapitalFractionSizer(Decimal("0.5"), round_lot=10)
    assert sizer.key == POSITION_SIZER_KEY_FIXED_CAPITAL_FRACTION
    assert sizer.round_lot == 10
    # 0.5 * 100000 / 100 = 500 affordable, already a whole lot of 10.
    assert sizer.shares_for_position(LONG_POSITION, FLAT_PRICE, CAPITAL) == 500
    # 0.5 * 100000 / 103 = 485 affordable, rounded down to 480.
    assert sizer.shares_for_position(LONG_POSITION, 103.0, CAPITAL) == 480


def test_a_signal_on_bar_ten_executes_on_bar_eleven_and_bar_zero_never_trades() -> None:
    result = simulate(
        positions_entering_at(SIGNAL_BAR), flat_prices(), FixedShareSizer(DEFAULT_FIXED_SHARES)
    )
    deltas = executed_deltas(result)
    assert deltas.iloc[SIGNAL_BAR] == 0
    assert deltas.iloc[EXECUTION_BAR] == DEFAULT_FIXED_SHARES
    assert deltas.iloc[0] == 0


def test_a_signal_on_bar_zero_still_trades_nothing_on_bar_zero() -> None:
    result = simulate(
        positions_entering_at(0), flat_prices(), FixedShareSizer(DEFAULT_FIXED_SHARES)
    )
    deltas = executed_deltas(result)
    assert deltas.iloc[0] == 0
    assert deltas.iloc[1] == DEFAULT_FIXED_SHARES


def test_the_share_count_is_priced_at_the_bar_the_order_is_placed_on() -> None:
    """The opposite of the behaviour this file used to assert: the count is
    quoted at the bar the order is placed on rather than at the first bar of
    the window. The position is then held at that count - a rising price is
    not a reason to re-trade a holding nobody asked to trade."""
    prices = rising_prices(step=1.0)
    sizer = FixedCapitalFractionSizer(HIGH_CAPITAL_FRACTION)

    result = simulate(positions_entering_at(ENTRY_SIGNAL_BAR), prices, sizer)

    deltas = executed_deltas(result)
    execution_close = close_at(prices, ENTRY_EXECUTION_BAR)
    assert deltas.iloc[ENTRY_EXECUTION_BAR] == sizer.shares_for_position(
        LONG_POSITION, execution_close, CAPITAL
    )
    assert deltas.iloc[ENTRY_EXECUTION_BAR] != sizer.shares_for_position(
        LONG_POSITION, close_at(prices, 0), CAPITAL
    )
    assert list(deltas[deltas != 0].index) == [prices.index[ENTRY_EXECUTION_BAR]]


def test_a_held_position_is_not_retraded_while_the_signal_is_unchanged() -> None:
    """An order exists only where the executed target position changes. The
    account holds what it bought, at the count it bought it at, however far
    the price travels in between: re-sizing a held position every bar would
    pay the statutory schedule twice a bar for an exposure nobody asked to
    change."""
    prices = rising_prices(step=1.0)

    result = simulate(
        positions_entering_at(ENTRY_SIGNAL_BAR),
        prices,
        FixedCapitalFractionSizer(HIGH_CAPITAL_FRACTION),
        cost_model=india_cost_model(),
    )

    held = result.holdings[SYMBOL]
    assert result.trade_count == ONE_TRADE
    assert (held.iloc[ENTRY_EXECUTION_BAR:] == held.iloc[ENTRY_EXECUTION_BAR]).all()
    assert (executed_deltas(result).iloc[ENTRY_EXECUTION_BAR + 1 :] == 0).all()


def test_a_grown_account_takes_a_proportionally_larger_position() -> None:
    """Sizing capital is the live equity read at the moment of the order, so
    the strategy compounds across successive entries: the second entry is
    taken at the same price as the first, but after a fifty percent gain has
    been realised, and buys half again as many shares."""
    prices = close_path([100.0, 100.0, 100.0, 150.0, 150.0, 150.0, 100.0, 100.0, 100.0, 100.0])
    states = positions([0, 1, 1, 1, 0, 0, 1, 1, 1, 1])

    result = simulate(states, prices, FixedCapitalFractionSizer(WHOLE_CAPITAL_FRACTION))

    entries = [delta for delta in executed_deltas(result) if delta > 0]
    assert entries == [FIRST_ENTRY_SHARES, SECOND_ENTRY_SHARES]


def test_the_repriced_target_stays_a_whole_round_lot() -> None:
    prices = rising_prices(step=1.0)
    sizer = FixedCapitalFractionSizer(WHOLE_CAPITAL_FRACTION, round_lot=CHOSEN_ROUND_LOT)

    result = simulate(positions_entering_at(ENTRY_SIGNAL_BAR), prices, sizer)

    assert (result.holdings[SYMBOL] % CHOSEN_ROUND_LOT == 0).all()
    assert result.holdings[SYMBOL].iloc[ENTRY_EXECUTION_BAR] == sizer.shares_for_position(
        LONG_POSITION, close_at(prices, ENTRY_EXECUTION_BAR), CAPITAL
    )


def test_a_late_entry_after_a_large_price_rise_is_affordable_at_a_high_fraction() -> None:
    """The case the frozen share count refused. The entry is placed
    sixteen bars into a window whose price has quadrupled, and the count the
    old rule would have carried from the first bar cannot be paid for at all.
    Sized at the price it actually pays, the order simply fits."""
    prices = rising_prices()
    sizer = FixedCapitalFractionSizer(HIGH_CAPITAL_FRACTION)
    entry_close = close_at(prices, LATE_EXECUTION_BAR)
    frozen_count = sizer.shares_for_position(LONG_POSITION, close_at(prices, 0), CAPITAL)
    assert Decimal(frozen_count) * Decimal(str(entry_close)) > CAPITAL, (
        "the case only makes its point while the first-bar count is unaffordable at the entry"
    )

    result = simulate(positions_entering_at(LATE_SIGNAL_BAR), prices, sizer)

    assert executed_deltas(result).iloc[LATE_EXECUTION_BAR] == sizer.shares_for_position(
        LONG_POSITION, entry_close, CAPITAL
    )
    assert (result.cash >= 0).all()


def test_a_flip_from_short_to_long_is_affordable_by_construction() -> None:
    """What is sized is the target, not the delta, so the cover and the new
    long leg - close to twice the equity in notional at this fraction - are
    paid for out of the proceeds the short is holding."""
    states = positions([0, -1, -1, -1, -1, 1, 1, 1, 1, 1])

    result = simulate(
        states,
        flat_prices(len(states)),
        FixedCapitalFractionSizer(HIGH_CAPITAL_FRACTION),
        cost_model=india_cost_model(),
    )

    assert result.holdings[SYMBOL].min() < 0
    assert result.holdings[SYMBOL].iloc[-1] > 0
    assert (result.cash >= 0).all()


def test_a_flip_from_short_to_long_after_the_price_moved_against_the_short() -> None:
    """The equity the long leg is sized from is whatever survived the short,
    which is the point of recomputing the target: a thirty percent rise while
    short shrinks the position the account then takes, rather than aborting
    the run."""
    prices = close_path([100.0, 100.0, 100.0, 100.0, 100.0, 130.0, 130.0, 130.0, 130.0, 130.0])
    states = positions([0, -1, -1, -1, -1, 1, 1, 1, 1, 1])
    sizer = FixedCapitalFractionSizer(HIGH_CAPITAL_FRACTION)

    result = simulate(states, prices, sizer, cost_model=india_cost_model())

    shorted = -result.holdings[SYMBOL].min()
    final_long = result.holdings[SYMBOL].iloc[-1]
    assert shorted > 0
    assert 0 < final_long < shorted
    assert (result.cash >= 0).all()


def test_a_target_that_leaves_nothing_for_the_charge_is_clamped_rather_than_refused() -> None:
    """The cash guard stays the safety net it was meant to be: the
    whole-capital target is trimmed by whole lots until the fill leaves the ledger non-negative
    after the cost model's charge."""
    sizer = FixedCapitalFractionSizer(WHOLE_CAPITAL_FRACTION)
    prices = flat_prices()

    result = simulate(
        positions_entering_at(ENTRY_SIGNAL_BAR), prices, sizer, cost_model=india_cost_model()
    )

    entered = int(result.holdings[SYMBOL].iloc[ENTRY_EXECUTION_BAR])
    unclamped = sizer.shares_for_position(LONG_POSITION, FLAT_PRICE, CAPITAL)
    assert 0 < entered < unclamped
    assert (result.cash >= 0).all()


def test_a_sizer_that_yields_no_shares_for_a_live_position_raises() -> None:
    with pytest.raises(ZeroPositionSizeError) as raised:
        simulate(
            positions_entering_at(ENTRY_SIGNAL_BAR),
            flat_prices(),
            FixedCapitalFractionSizer(Decimal("0.0001")),
        )
    assert raised.value.error_code == "ERR_ZERO_POSITION_SIZE"


def test_a_sizer_that_yields_a_fractional_count_raises() -> None:
    with pytest.raises(NonIntegralTradeError) as raised:
        simulate(positions_entering_at(ENTRY_SIGNAL_BAR), flat_prices(), ScriptedSizer(10.5))
    assert raised.value.error_code == "ERR_NON_INTEGRAL_TRADE"


def test_the_registry_serves_both_builtin_sizers_and_rejects_an_unknown_key() -> None:
    registry = PositionSizerRegistry()
    register_builtin_position_sizers(registry)
    assert {definition.key for definition in registry.all()} == {
        POSITION_SIZER_KEY_FIXED_CAPITAL_FRACTION,
        POSITION_SIZER_KEY_FIXED_SHARES,
    }
    built = registry.get(POSITION_SIZER_KEY_FIXED_SHARES).factory(shares=DEFAULT_FIXED_SHARES)
    assert built.shares_for_position(LONG_POSITION, FLAT_PRICE, CAPITAL) == DEFAULT_FIXED_SHARES
    with pytest.raises(UnknownPositionSizerError) as raised:
        registry.get("no_such_sizer")
    assert raised.value.error_code == "ERR_UNKNOWN_POSITION_SIZER"


def test_the_sizing_path_reproduces_the_recorded_reference_parity_trade_frame() -> None:
    """FixedShareSizer(1000) plus the one-bar delay must still produce exactly
    the committed order set. A fixed count does not move with the equity, so
    pricing the order at its own bar cannot change it."""
    target_positions = pd.read_csv(
        FIXTURES / "reference_parity_positions.csv", index_col="date", parse_dates=["date"]
    )["target_position"]
    prices = pd.read_csv(
        FIXTURES / "reference_parity_prices.csv", index_col="date", parse_dates=["date"]
    )[PARITY_SYMBOL]
    expected = pd.read_csv(
        FIXTURES / "reference_parity_trades.csv", index_col="date", parse_dates=["date"]
    )[PARITY_SYMBOL]

    result = simulate(
        target_positions,
        prices,
        FixedShareSizer(DEFAULT_FIXED_SHARES),
        cost_model=FlatCommissionCostModel(
            FLAT_COMMISSION_DEFAULT, ProportionalImpactModel(FLAT_IMPACT_DEFAULT), EXCHANGE_KEYS
        ),
        symbol=PARITY_SYMBOL,
        allow_short=False,
    )

    pd.testing.assert_series_equal(
        executed_deltas(result, PARITY_SYMBOL), expected, check_names=False
    )


def test_the_walk_reports_the_sessions_it_spent_in_the_market() -> None:
    """Exposure's two inputs. Entering at bar 3 of 20 leaves 17 sessions
    holding a position, because the bar the order fills on is already a held
    session."""
    result = simulate(
        positions_entering_at(ENTRY_SIGNAL_BAR),
        flat_prices(),
        FixedShareSizer(FIRST_ENTRY_SHARES),
    )

    assert result.activity.total_sessions == BARS
    assert result.activity.sessions_in_market == BARS - ENTRY_EXECUTION_BAR


def test_a_walk_that_never_trades_is_never_in_the_market() -> None:
    result = simulate(
        positions([FLAT_POSITION] * BARS), flat_prices(), FixedShareSizer(FIRST_ENTRY_SHARES)
    )

    assert result.activity.sessions_in_market == 0
    assert result.activity.traded_notional == NO_MONEY
    assert result.activity.round_trips == ()
    assert result.activity.average_equity == CAPITAL


def test_traded_notional_accumulates_the_absolute_size_of_every_fill() -> None:
    """Turnover's numerator: a flip is sold and bought in one bar, and both
    legs count."""
    result = simulate(
        positions([FLAT_POSITION] * BARS), flat_prices(), FixedShareSizer(FIRST_ENTRY_SHARES)
    )
    assert result.activity.traded_notional == NO_MONEY

    entered = simulate(
        positions_entering_at(ENTRY_SIGNAL_BAR),
        flat_prices(),
        FixedShareSizer(FIRST_ENTRY_SHARES),
    )

    assert entered.trade_count == ONE_TRADE
    assert entered.activity.traded_notional == Decimal(FIRST_ENTRY_SHARES) * Decimal(
        str(FLAT_PRICE)
    )
    # Turnover's denominator: flat prices and no charges leave equity at the
    # starting capital for every session.
    assert entered.activity.average_equity == CAPITAL


def test_the_walk_pairs_its_own_fills_into_round_trips() -> None:
    """A long entry held to a closing flat target, paired by the simulator
    rather than reconstructed from the stored ledger later."""
    states = [FLAT_POSITION] * BARS
    for bar in range(ENTRY_SIGNAL_BAR, LATE_SIGNAL_BAR):
        states[bar] = LONG_POSITION
    prices = rising_prices()

    result = simulate(positions(states), prices, FixedShareSizer(FIRST_ENTRY_SHARES))

    assert len(result.activity.round_trips) == ONE_TRADE
    trip = result.activity.round_trips[0]
    assert trip.symbol == SYMBOL
    # The affordability clamp decided the count, so the trip reports what was
    # actually filled rather than what the sizer asked for.
    assert trip.shares == int(result.holdings[SYMBOL].iloc[ENTRY_EXECUTION_BAR])
    assert trip.entry_price == Decimal(str(close_at(prices, ENTRY_EXECUTION_BAR)))
    assert trip.exit_price == Decimal(str(close_at(prices, LATE_EXECUTION_BAR)))
    assert trip.gross_profit == (trip.exit_price - trip.entry_price) * Decimal(trip.shares)
    # No charges in the default cost model, so gross and net agree.
    assert trip.net_profit == trip.gross_profit
