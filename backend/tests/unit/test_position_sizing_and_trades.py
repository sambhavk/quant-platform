"""S-6.11: position sizing, the execution delay and the error classes the
trade builder raises (AC-leak-1, AC-sim-5's sizer half)."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pandas as pd
import pytest

from app.constants.simulation import (
    DEFAULT_FIXED_SHARES,
    POSITION_SIZER_KEY_FIXED_CAPITAL_FRACTION,
    POSITION_SIZER_KEY_FIXED_SHARES,
)
from app.domain.indicators.parameter_spec import ParameterSpec
from app.domain.simulation.builtin_position_sizers import register_builtin_position_sizers
from app.domain.simulation.fixed_capital_fraction_sizer import FixedCapitalFractionSizer
from app.domain.simulation.fixed_share_sizer import FixedShareSizer
from app.domain.simulation.position_sizer import PositionSizer
from app.domain.simulation.position_sizer_registry import PositionSizerRegistry
from app.domain.simulation.trade_builder import TradeBuilder
from app.exceptions.non_integral_trade_error import NonIntegralTradeError
from app.exceptions.unknown_position_sizer_error import UnknownPositionSizerError
from app.exceptions.zero_position_size_error import ZeroPositionSizeError

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
SYMBOL = "RELIANCE"
BARS = 20
FLAT_PRICE = 100.0
CAPITAL = Decimal("100000")
SIGNAL_BAR = 10
EXECUTION_BAR = 11


def flat_prices(bar_count: int = BARS, price: float = FLAT_PRICE) -> pd.Series:
    index = pd.bdate_range("2024-01-01", periods=bar_count)
    return pd.Series(price, index=index, dtype=float, name=SYMBOL)


def positions_entering_at(bar: int, bar_count: int = BARS) -> pd.Series:
    values = [0] * bar_count
    for later in range(bar, bar_count):
        values[later] = 1
    return pd.Series(values, index=flat_prices(bar_count).index, dtype=int)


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
    assert sizer.shares_for_position(1, FLAT_PRICE, CAPITAL) == DEFAULT_FIXED_SHARES
    assert sizer.shares_for_position(-1, FLAT_PRICE, CAPITAL) == -DEFAULT_FIXED_SHARES
    assert sizer.shares_for_position(0, FLAT_PRICE, CAPITAL) == 0


def test_fixed_capital_fraction_sizer_rounds_down_to_a_whole_round_lot() -> None:
    sizer = FixedCapitalFractionSizer(Decimal("0.5"), round_lot=10)
    assert sizer.key == POSITION_SIZER_KEY_FIXED_CAPITAL_FRACTION
    # 0.5 * 100000 / 100 = 500 affordable, already a whole lot of 10.
    assert sizer.shares_for_position(1, FLAT_PRICE, CAPITAL) == 500
    # 0.5 * 100000 / 103 = 485 affordable, rounded down to 480.
    assert sizer.shares_for_position(1, 103.0, CAPITAL) == 480


def test_a_signal_on_bar_ten_executes_on_bar_eleven_and_bar_zero_never_trades() -> None:
    """AC-leak-1."""
    builder = TradeBuilder(FixedShareSizer(DEFAULT_FIXED_SHARES))
    trades = builder.build(SYMBOL, positions_entering_at(SIGNAL_BAR), flat_prices(), CAPITAL)
    assert trades.iloc[SIGNAL_BAR][SYMBOL] == 0
    assert trades.iloc[EXECUTION_BAR][SYMBOL] == DEFAULT_FIXED_SHARES
    assert trades.iloc[0][SYMBOL] == 0


def test_a_signal_on_bar_zero_still_trades_nothing_on_bar_zero() -> None:
    builder = TradeBuilder(FixedShareSizer(DEFAULT_FIXED_SHARES))
    trades = builder.build(SYMBOL, positions_entering_at(0), flat_prices(), CAPITAL)
    assert trades.iloc[0][SYMBOL] == 0
    assert trades.iloc[1][SYMBOL] == DEFAULT_FIXED_SHARES


def test_the_share_count_is_priced_at_the_first_bar_so_it_stays_constant() -> None:
    rising = pd.Series([100.0 + bar for bar in range(BARS)], index=flat_prices().index, dtype=float)
    builder = TradeBuilder(FixedCapitalFractionSizer(Decimal("1.0")))
    trades = builder.build(SYMBOL, positions_entering_at(2), rising, CAPITAL)
    traded = trades[trades[SYMBOL] != 0]
    assert len(traded) == 1
    assert traded.iloc[0][SYMBOL] == 1000


def test_a_sizer_that_yields_no_shares_for_a_live_position_raises() -> None:
    builder = TradeBuilder(FixedCapitalFractionSizer(Decimal("0.0001")))
    with pytest.raises(ZeroPositionSizeError) as raised:
        builder.build(SYMBOL, positions_entering_at(2), flat_prices(), CAPITAL)
    assert raised.value.error_code == "ERR_ZERO_POSITION_SIZE"


def test_a_sizer_that_yields_a_fractional_count_raises() -> None:
    builder = TradeBuilder(ScriptedSizer(10.5))
    with pytest.raises(NonIntegralTradeError) as raised:
        builder.build(SYMBOL, positions_entering_at(2), flat_prices(), CAPITAL)
    assert raised.value.error_code == "ERR_NON_INTEGRAL_TRADE"


def test_the_registry_serves_both_builtin_sizers_and_rejects_an_unknown_key() -> None:
    registry = PositionSizerRegistry()
    register_builtin_position_sizers(registry)
    assert {definition.key for definition in registry.all()} == {
        POSITION_SIZER_KEY_FIXED_CAPITAL_FRACTION,
        POSITION_SIZER_KEY_FIXED_SHARES,
    }
    built = registry.get(POSITION_SIZER_KEY_FIXED_SHARES).factory(shares=DEFAULT_FIXED_SHARES)
    assert built.shares_for_position(1, FLAT_PRICE, CAPITAL) == DEFAULT_FIXED_SHARES
    with pytest.raises(UnknownPositionSizerError) as raised:
        registry.get("no_such_sizer")
    assert raised.value.error_code == "ERR_UNKNOWN_POSITION_SIZER"


def test_the_builder_reproduces_the_recorded_ml4t_parity_trade_frame() -> None:
    """The sizer half of AC-sim-5: FixedShareSizer(1000) plus the one-bar
    delay must produce exactly the committed ML4T order set."""
    positions = pd.read_csv(
        FIXTURES / "ml4t_parity_positions.csv", index_col="date", parse_dates=["date"]
    )["target_position"]
    prices = pd.read_csv(
        FIXTURES / "ml4t_parity_prices.csv", index_col="date", parse_dates=["date"]
    )["JPM"]
    expected = pd.read_csv(
        FIXTURES / "ml4t_parity_trades.csv", index_col="date", parse_dates=["date"]
    )
    builder = TradeBuilder(FixedShareSizer(DEFAULT_FIXED_SHARES))
    built = builder.build("JPM", positions, prices, Decimal("100000"))
    pd.testing.assert_frame_equal(built, expected, check_names=False)
