"""Indicator warmup rules and the rule-builder preset thresholds (S-11.3).
Each indicator's own default and bounds are declared in its ParameterSpec
tuple in app/domain/indicators/<key>.py, built from the scalars here."""

from __future__ import annotations

from typing import Final

MINIMUM_WARMUP_BARS: Final = 30
MAX_INDICATOR_WINDOW: Final = 250
SPAN_WARMUP_MULTIPLIER: Final = 2

RSI_OVERBOUGHT: Final = 70
RSI_OVERSOLD: Final = 30
BOLLINGER_UPPER_BAND: Final = 1.0
BOLLINGER_LOWER_BAND: Final = -1.0
BOLLINGER_MEAN: Final = 0.0
MOMENTUM_THRESHOLD: Final = 0.05
PPO_TREND_CUTOFF: Final = 0.0

INDICATOR_KEY_BOLLINGER_PERCENT_B: Final = "bollinger_percent_b"
INDICATOR_KEY_RELATIVE_STRENGTH_INDEX: Final = "relative_strength_index"
INDICATOR_KEY_MOMENTUM: Final = "momentum"
INDICATOR_KEY_MACD_HISTOGRAM: Final = "macd_histogram"
INDICATOR_KEY_PERCENTAGE_PRICE_OSCILLATOR: Final = "percentage_price_oscillator"
INDICATOR_KEY_SIMPLE_MOVING_AVERAGE_RATIO: Final = "simple_moving_average_ratio"
INDICATOR_KEY_ANNUALISED_VOLATILITY: Final = "annualised_volatility"

MINIMUM_INDICATOR_WINDOW: Final = 2
MINIMUM_SPAN: Final = 2

BOLLINGER_WINDOW_DEFAULT: Final = 20
BOLLINGER_NUM_STD_DEFAULT: Final = 2.0
BOLLINGER_NUM_STD_MINIMUM: Final = 0.5
BOLLINGER_NUM_STD_MAXIMUM: Final = 5.0

RSI_WINDOW_DEFAULT: Final = 14
RSI_SMOOTHING_WILDER: Final = "wilder"
RSI_SMOOTHING_SIMPLE: Final = "simple"
RSI_SMOOTHING_VALUES: Final[tuple[str, ...]] = (RSI_SMOOTHING_WILDER, RSI_SMOOTHING_SIMPLE)
RSI_SCALE: Final = 100.0

MOMENTUM_WINDOW_DEFAULT: Final = 10

MACD_FAST_SPAN_DEFAULT: Final = 12
MACD_SLOW_SPAN_DEFAULT: Final = 26
MACD_SIGNAL_SPAN_DEFAULT: Final = 9

PPO_FAST_SPAN_DEFAULT: Final = 12
PPO_SLOW_SPAN_DEFAULT: Final = 26
PPO_SCALE: Final = 100.0

SMA_RATIO_WINDOW_DEFAULT: Final = 50

VOLATILITY_WINDOW_DEFAULT: Final = 20
DEFAULT_TRADING_DAYS_PER_YEAR: Final = 252
MINIMUM_TRADING_DAYS_PER_YEAR: Final = 200
MAXIMUM_TRADING_DAYS_PER_YEAR: Final = 366
