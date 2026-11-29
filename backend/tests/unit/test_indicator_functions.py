"""S-6.5. Pure functions over a deterministic 300-bar series with
hand-computed expectations, so a changed formula fails here rather than in a
backtest number nobody can check."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from app.constants.indicators import (
    BOLLINGER_NUM_STD_DEFAULT,
    BOLLINGER_WINDOW_DEFAULT,
    MACD_FAST_SPAN_DEFAULT,
    MACD_SIGNAL_SPAN_DEFAULT,
    MACD_SLOW_SPAN_DEFAULT,
    MOMENTUM_WINDOW_DEFAULT,
    RSI_SMOOTHING_SIMPLE,
    RSI_SMOOTHING_WILDER,
    RSI_WINDOW_DEFAULT,
    SMA_RATIO_WINDOW_DEFAULT,
    VOLATILITY_WINDOW_DEFAULT,
)
from app.domain.indicators import indicator_functions

BAR_COUNT = 300
TOLERANCE = 1e-9
RSI_FLOOR = 0.0
RSI_CEILING = 100.0
SEED = 42
TRADING_DAYS_PER_YEAR = 252


@pytest.fixture
def prices() -> pd.Series:
    """A trending series with curvature, so a rolling window and an
    exponential window cannot coincide by accident."""
    index = pd.bdate_range("2020-01-01", periods=BAR_COUNT)
    steps = np.linspace(0, 6 * np.pi, BAR_COUNT)
    values = 100.0 + 0.1 * np.arange(BAR_COUNT) + 5.0 * np.sin(steps)
    return pd.Series(values, index=index, name="TEST")


def test_bollinger_percent_b_matches_the_hand_computed_value(prices: pd.Series) -> None:
    """AC-ind-2."""
    result = indicator_functions.bollinger_percent_b(
        prices, BOLLINGER_WINDOW_DEFAULT, BOLLINGER_NUM_STD_DEFAULT
    )

    window = prices.iloc[-BOLLINGER_WINDOW_DEFAULT:]
    expected = (prices.iloc[-1] - window.mean()) / (BOLLINGER_NUM_STD_DEFAULT * window.std(ddof=1))

    assert result.index.equals(prices.index)
    assert result.iloc[-1] == pytest.approx(expected, abs=TOLERANCE)
    assert result.iloc[: BOLLINGER_WINDOW_DEFAULT - 1].isna().all()


def test_wilder_and_simple_rsi_differ_and_both_stay_in_range(prices: pd.Series) -> None:
    """AC-ind-4. The simple form is the ML4T one, kept so an older result can
    be reproduced; Wilder is the default because it matches charting tools."""
    wilder = indicator_functions.relative_strength_index(
        prices, RSI_WINDOW_DEFAULT, RSI_SMOOTHING_WILDER
    )
    simple = indicator_functions.relative_strength_index(
        prices, RSI_WINDOW_DEFAULT, RSI_SMOOTHING_SIMPLE
    )

    for series in (wilder, simple):
        values = series.dropna()
        assert values.between(RSI_FLOOR, RSI_CEILING).all()
    assert abs(wilder.iloc[-1] - simple.iloc[-1]) > 1e-6


def test_simple_rsi_reproduces_the_ml4t_rolling_mean_form(prices: pd.Series) -> None:
    result = indicator_functions.relative_strength_index(
        prices, RSI_WINDOW_DEFAULT, RSI_SMOOTHING_SIMPLE
    )

    change = prices.diff()
    average_gain = change.clip(lower=0).rolling(RSI_WINDOW_DEFAULT).mean()
    average_loss = -change.clip(upper=0).rolling(RSI_WINDOW_DEFAULT).mean()
    expected = 100 - 100 / (1 + average_gain / average_loss)

    pd.testing.assert_series_equal(result, expected)


def test_momentum_is_the_ratio_to_the_bar_window_bars_ago(prices: pd.Series) -> None:
    result = indicator_functions.momentum(prices, MOMENTUM_WINDOW_DEFAULT)

    expected = prices.iloc[-1] / prices.iloc[-1 - MOMENTUM_WINDOW_DEFAULT] - 1

    assert result.iloc[-1] == pytest.approx(expected, abs=TOLERANCE)
    assert result.iloc[:MOMENTUM_WINDOW_DEFAULT].isna().all()


def test_macd_histogram_is_the_line_minus_its_signal(prices: pd.Series) -> None:
    result = indicator_functions.macd_histogram(
        prices, MACD_FAST_SPAN_DEFAULT, MACD_SLOW_SPAN_DEFAULT, MACD_SIGNAL_SPAN_DEFAULT
    )

    line = (
        prices.ewm(span=MACD_FAST_SPAN_DEFAULT, adjust=False).mean()
        - prices.ewm(span=MACD_SLOW_SPAN_DEFAULT, adjust=False).mean()
    )
    expected = line - line.ewm(span=MACD_SIGNAL_SPAN_DEFAULT, adjust=False).mean()

    pd.testing.assert_series_equal(result, expected)
    assert result.notna().all(), "an exponential average has no null warmup rows"


def test_percentage_price_oscillator_is_a_percentage(prices: pd.Series) -> None:
    result = indicator_functions.percentage_price_oscillator(prices)

    fast = prices.ewm(span=MACD_FAST_SPAN_DEFAULT, adjust=False).mean()
    slow = prices.ewm(span=MACD_SLOW_SPAN_DEFAULT, adjust=False).mean()
    expected = (fast - slow) / slow * 100

    pd.testing.assert_series_equal(result, expected)


def test_moving_average_ratio_is_zero_on_a_flat_series() -> None:
    flat = pd.Series([50.0] * BAR_COUNT, index=pd.bdate_range("2020-01-01", periods=BAR_COUNT))

    result = indicator_functions.simple_moving_average_ratio(flat, SMA_RATIO_WINDOW_DEFAULT)

    assert result.dropna().abs().max() == pytest.approx(0.0, abs=TOLERANCE)


def test_annualised_volatility_scales_the_rolling_standard_deviation(prices: pd.Series) -> None:
    result = indicator_functions.annualised_volatility(
        prices, VOLATILITY_WINDOW_DEFAULT, TRADING_DAYS_PER_YEAR
    )

    daily = prices.pct_change()
    expected = daily.rolling(VOLATILITY_WINDOW_DEFAULT).std(ddof=1) * np.sqrt(TRADING_DAYS_PER_YEAR)

    pd.testing.assert_series_equal(result, expected)
    assert (result.dropna() >= 0).all()


def test_volatility_of_a_flat_series_is_zero() -> None:
    flat = pd.Series([50.0] * BAR_COUNT, index=pd.bdate_range("2020-01-01", periods=BAR_COUNT))

    result = indicator_functions.annualised_volatility(flat)

    assert result.dropna().abs().max() == pytest.approx(0.0, abs=TOLERANCE)
