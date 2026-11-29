"""The built-in indicators (S-6.5), ported from the user's own ML4T
p6_indicator_evaluations/indicators.py (S-25.3).

Pure functions of a close series returning a series on the same index:
indicators are stateless, so the catalog entry is a definition wrapping a
function rather than a class (S-24.4). The numerical logic is the ML4T logic
unchanged, except for the Wilder smoothing option on the RSI, which is the one
adaptation S-25.3 permits.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from app.constants.indicators import (
    BOLLINGER_NUM_STD_DEFAULT,
    BOLLINGER_WINDOW_DEFAULT,
    DEFAULT_TRADING_DAYS_PER_YEAR,
    MACD_FAST_SPAN_DEFAULT,
    MACD_SIGNAL_SPAN_DEFAULT,
    MACD_SLOW_SPAN_DEFAULT,
    MOMENTUM_WINDOW_DEFAULT,
    PPO_FAST_SPAN_DEFAULT,
    PPO_SCALE,
    PPO_SLOW_SPAN_DEFAULT,
    RSI_SCALE,
    RSI_SMOOTHING_SIMPLE,
    RSI_SMOOTHING_WILDER,
    RSI_WINDOW_DEFAULT,
    SMA_RATIO_WINDOW_DEFAULT,
    VOLATILITY_WINDOW_DEFAULT,
)

STANDARD_DEVIATION_DEGREES_OF_FREEDOM = 1


def bollinger_percent_b(
    prices: pd.Series,
    window: int = BOLLINGER_WINDOW_DEFAULT,
    num_std: float = BOLLINGER_NUM_STD_DEFAULT,
) -> pd.Series:
    """(price - SMA(window)) / (num_std * rolling_std(window)), ddof = 1."""
    rolling_mean = prices.rolling(window).mean()
    rolling_std = prices.rolling(window).std(ddof=STANDARD_DEVIATION_DEGREES_OF_FREEDOM)
    return (prices - rolling_mean) / (num_std * rolling_std)


def relative_strength_index(
    prices: pd.Series,
    window: int = RSI_WINDOW_DEFAULT,
    smoothing: str = RSI_SMOOTHING_WILDER,
) -> pd.Series:
    """Wilder smoothing by default, so values match standard charting tools;
    `simple` reproduces the ML4T rolling-mean form exactly."""
    daily_change = prices.diff()
    gains = daily_change.clip(lower=0)
    losses = -daily_change.clip(upper=0)
    if smoothing == RSI_SMOOTHING_SIMPLE:
        average_gain = gains.rolling(window).mean()
        average_loss = losses.rolling(window).mean()
    else:
        alpha = 1 / window
        average_gain = gains.ewm(alpha=alpha, adjust=False).mean()
        average_loss = losses.ewm(alpha=alpha, adjust=False).mean()
    relative_strength = average_gain / average_loss
    return RSI_SCALE - RSI_SCALE / (1 + relative_strength)


def momentum(prices: pd.Series, window: int = MOMENTUM_WINDOW_DEFAULT) -> pd.Series:
    return prices / prices.shift(window) - 1


def _macd_line_and_signal(
    prices: pd.Series,
    fast_span: int,
    slow_span: int,
    signal_span: int,
) -> tuple[pd.Series, pd.Series]:
    macd_line = (
        prices.ewm(span=fast_span, adjust=False).mean()
        - prices.ewm(span=slow_span, adjust=False).mean()
    )
    signal_line = macd_line.ewm(span=signal_span, adjust=False).mean()
    return macd_line, signal_line


def macd_histogram(
    prices: pd.Series,
    fast_span: int = MACD_FAST_SPAN_DEFAULT,
    slow_span: int = MACD_SLOW_SPAN_DEFAULT,
    signal_span: int = MACD_SIGNAL_SPAN_DEFAULT,
) -> pd.Series:
    macd_line, signal_line = _macd_line_and_signal(prices, fast_span, slow_span, signal_span)
    return macd_line - signal_line


def percentage_price_oscillator(
    prices: pd.Series,
    fast_span: int = PPO_FAST_SPAN_DEFAULT,
    slow_span: int = PPO_SLOW_SPAN_DEFAULT,
) -> pd.Series:
    fast_ema = prices.ewm(span=fast_span, adjust=False).mean()
    slow_ema = prices.ewm(span=slow_span, adjust=False).mean()
    return (fast_ema - slow_ema) / slow_ema * PPO_SCALE


def simple_moving_average_ratio(
    prices: pd.Series, window: int = SMA_RATIO_WINDOW_DEFAULT
) -> pd.Series:
    return prices / prices.rolling(window).mean() - 1


def annualised_volatility(
    prices: pd.Series,
    window: int = VOLATILITY_WINDOW_DEFAULT,
    trading_days_per_year: int = DEFAULT_TRADING_DAYS_PER_YEAR,
) -> pd.Series:
    daily_return = prices.pct_change()
    rolling = daily_return.rolling(window).std(ddof=STANDARD_DEVIATION_DEGREES_OF_FREEDOM)
    return pd.Series(rolling * float(np.sqrt(trading_days_per_year)), index=prices.index)
