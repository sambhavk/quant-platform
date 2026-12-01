"""The single call site that populates IndicatorRegistry (S-24.4).

A new indicator is one function, one definition here and one unit test. The
warmup_contribution of each parameter is the only thing IndicatorService needs
to size a warmup, which is why MACD's fast span declares none: the slow span
and the signal span already dominate the lookback it needs.

The prose on each definition seeds the indicator screens (S-25.2 G-1) and the
first stored configuration; after that the configuration owns the notes and the
axis. None of the seven is price-valued - every one is a ratio, a percentage or
a bounded score - so none declares default_plot_axis and all seven take the
oscillator axis from IndicatorDefinition.
"""

from __future__ import annotations

from app.constants.indicators import (
    BOLLINGER_NUM_STD_DEFAULT,
    BOLLINGER_NUM_STD_MAXIMUM,
    BOLLINGER_NUM_STD_MINIMUM,
    BOLLINGER_WINDOW_DEFAULT,
    DEFAULT_TRADING_DAYS_PER_YEAR,
    INDICATOR_KEY_ANNUALISED_VOLATILITY,
    INDICATOR_KEY_BOLLINGER_PERCENT_B,
    INDICATOR_KEY_MACD_HISTOGRAM,
    INDICATOR_KEY_MOMENTUM,
    INDICATOR_KEY_PERCENTAGE_PRICE_OSCILLATOR,
    INDICATOR_KEY_RELATIVE_STRENGTH_INDEX,
    INDICATOR_KEY_SIMPLE_MOVING_AVERAGE_RATIO,
    MACD_FAST_SPAN_DEFAULT,
    MACD_SIGNAL_SPAN_DEFAULT,
    MACD_SLOW_SPAN_DEFAULT,
    MAX_INDICATOR_WINDOW,
    MAXIMUM_TRADING_DAYS_PER_YEAR,
    MINIMUM_INDICATOR_WINDOW,
    MINIMUM_SPAN,
    MINIMUM_TRADING_DAYS_PER_YEAR,
    MOMENTUM_WINDOW_DEFAULT,
    PPO_FAST_SPAN_DEFAULT,
    PPO_SLOW_SPAN_DEFAULT,
    RSI_SMOOTHING_VALUES,
    RSI_SMOOTHING_WILDER,
    RSI_WINDOW_DEFAULT,
    SMA_RATIO_WINDOW_DEFAULT,
    VOLATILITY_WINDOW_DEFAULT,
)
from app.domain.indicators import indicator_functions
from app.domain.indicators.indicator_definition import IndicatorDefinition
from app.domain.indicators.indicator_registry import IndicatorRegistry
from app.domain.indicators.parameter_spec import (
    KIND_ENUM,
    KIND_FLOAT,
    KIND_INT,
    WARMUP_NONE,
    WARMUP_SPAN,
    WARMUP_WINDOW,
    ParameterSpec,
)


def _window_spec(
    default: int, description: str, label: str = "Window", name: str = "window"
) -> ParameterSpec:
    return ParameterSpec(
        name=name,
        label=label,
        kind=KIND_INT,
        default=default,
        description=description,
        minimum=MINIMUM_INDICATOR_WINDOW,
        maximum=MAX_INDICATOR_WINDOW,
        warmup_contribution=WARMUP_WINDOW,
    )


def _span_spec(
    name: str, label: str, default: int, lengthens_lookback: bool, description: str
) -> ParameterSpec:
    return ParameterSpec(
        name=name,
        label=label,
        kind=KIND_INT,
        default=default,
        description=description,
        minimum=MINIMUM_SPAN,
        maximum=MAX_INDICATOR_WINDOW,
        warmup_contribution=WARMUP_SPAN if lengthens_lookback else WARMUP_NONE,
    )


def register_builtin_indicators(registry: IndicatorRegistry) -> None:
    registry.register(
        IndicatorDefinition(
            key=INDICATOR_KEY_BOLLINGER_PERCENT_B,
            label="Bollinger %B",
            function=indicator_functions.bollinger_percent_b,
            output_name=INDICATOR_KEY_BOLLINGER_PERCENT_B,
            description=(
                "Where the close sits inside its Bollinger band, as a fraction: 0 is the "
                "lower band and 1 is the upper."
            ),
            default_reading_note=(
                "Below 0.0 the close is under the lower band, above 1.0 it is over the "
                "upper band. Read as mean reversion, a value near 0 is stretched down and "
                "likely to bounce. Read as trend, a push past 1.0 is a breakout worth "
                "following. The indicator does not pick between the two readings; the "
                "strategy does."
            ),
            default_caveat_note=(
                "Unbounded, not 0 to 1. A tree learner handles that; a threshold rule "
                'written as "below 0.05" does not fire the same way on a volatile symbol.'
            ),
            parameters=(
                _window_spec(
                    BOLLINGER_WINDOW_DEFAULT,
                    "Sessions in the moving average and the standard deviation.",
                ),
                ParameterSpec(
                    name="num_std",
                    label="Standard deviations",
                    kind=KIND_FLOAT,
                    default=BOLLINGER_NUM_STD_DEFAULT,
                    description="How far the bands sit from the average.",
                    minimum=BOLLINGER_NUM_STD_MINIMUM,
                    maximum=BOLLINGER_NUM_STD_MAXIMUM,
                    warmup_contribution=WARMUP_NONE,
                ),
            ),
        )
    )
    registry.register(
        IndicatorDefinition(
            key=INDICATOR_KEY_RELATIVE_STRENGTH_INDEX,
            label="Relative Strength Index",
            function=indicator_functions.relative_strength_index,
            output_name=INDICATOR_KEY_RELATIVE_STRENGTH_INDEX,
            description="How much of recent movement was upward, on a 0 to 100 scale.",
            default_reading_note=(
                "Above 70 the recent sessions were mostly up, below 30 mostly down. Read "
                "as mean reversion, those are the stretched ends. Read as trend, a reading "
                "that stays above 50 through a rally is the rally confirming itself."
            ),
            default_caveat_note=(
                "Bounded at 0 and 100, so it saturates: a symbol that trends for months "
                "sits near the top and stops distinguishing one session from the next."
            ),
            parameters=(
                _window_spec(RSI_WINDOW_DEFAULT, "Sessions of gains and losses averaged together."),
                ParameterSpec(
                    name="smoothing",
                    label="Smoothing",
                    kind=KIND_ENUM,
                    default=RSI_SMOOTHING_WILDER,
                    description="Wilder's running average, or a simple mean over the window.",
                    allowed_values=RSI_SMOOTHING_VALUES,
                    warmup_contribution=WARMUP_NONE,
                ),
            ),
        )
    )
    registry.register(
        IndicatorDefinition(
            key=INDICATOR_KEY_MOMENTUM,
            label="Momentum",
            function=indicator_functions.momentum,
            output_name=INDICATOR_KEY_MOMENTUM,
            description="Price now against price N sessions ago, as a ratio.",
            default_reading_note=(
                "Above 1.0 the close is higher than it was N sessions back, below 1.0 "
                "lower. The distance from 1.0 is the size of the move, not its quality."
            ),
            default_caveat_note=(
                "It compares two single sessions and ignores everything between them, so "
                "one gap or one bad print moves it as much as a month of drift."
            ),
            parameters=(
                _window_spec(
                    MOMENTUM_WINDOW_DEFAULT, "How many sessions back the comparison reaches."
                ),
            ),
        )
    )
    registry.register(
        IndicatorDefinition(
            key=INDICATOR_KEY_MACD_HISTOGRAM,
            label="MACD histogram",
            function=indicator_functions.macd_histogram,
            output_name=INDICATOR_KEY_MACD_HISTOGRAM,
            description="The gap between two exponential averages and its own average.",
            default_reading_note=(
                "Positive means the fast average is above the slow one and pulling away; a "
                "sign change is the crossover. The size is the width of the gap, in the "
                "price's own units."
            ),
            default_caveat_note=(
                "Scaled in rupees, so a value is not comparable between a 200 rupee symbol "
                "and a 3,000 rupee one. Use the percentage price oscillator when you need "
                "that comparison."
            ),
            parameters=(
                _span_spec(
                    "fast_span",
                    "Fast span",
                    MACD_FAST_SPAN_DEFAULT,
                    False,
                    "Span of the faster exponential average.",
                ),
                _span_spec(
                    "slow_span",
                    "Slow span",
                    MACD_SLOW_SPAN_DEFAULT,
                    True,
                    "Span of the slower exponential average.",
                ),
                _span_spec(
                    "signal_span",
                    "Signal span",
                    MACD_SIGNAL_SPAN_DEFAULT,
                    True,
                    "Span of the average subtracted from the gap.",
                ),
            ),
        )
    )
    registry.register(
        IndicatorDefinition(
            key=INDICATOR_KEY_PERCENTAGE_PRICE_OSCILLATOR,
            label="Percentage price oscillator",
            function=indicator_functions.percentage_price_oscillator,
            output_name=INDICATOR_KEY_PERCENTAGE_PRICE_OSCILLATOR,
            description="The same gap as MACD, as a percentage of the slower average.",
            default_reading_note=(
                "Positive means the fast average is above the slow one. Because it is a "
                "percentage, a reading of 2.0 means the same thing on any symbol at any "
                "price."
            ),
            default_caveat_note=(
                "Dividing by the slower average makes it unstable when that average is "
                "near zero, which does not happen for an equity close but does for a spread."
            ),
            parameters=(
                _span_spec(
                    "fast_span",
                    "Fast span",
                    PPO_FAST_SPAN_DEFAULT,
                    False,
                    "Span of the faster exponential average.",
                ),
                _span_spec(
                    "slow_span",
                    "Slow span",
                    PPO_SLOW_SPAN_DEFAULT,
                    True,
                    "Span of the slower exponential average.",
                ),
            ),
        )
    )
    registry.register(
        IndicatorDefinition(
            key=INDICATOR_KEY_SIMPLE_MOVING_AVERAGE_RATIO,
            label="Price to moving average ratio",
            function=indicator_functions.simple_moving_average_ratio,
            output_name=INDICATOR_KEY_SIMPLE_MOVING_AVERAGE_RATIO,
            description="Close divided by its own moving average.",
            default_reading_note=(
                "Above 1.0 the close is above its average, below 1.0 under it. A reading of "
                "1.05 is five percent above the average, on any symbol."
            ),
            default_caveat_note=(
                "Centred on 1.0 rather than 0.0. A threshold rule written for a "
                "zero-centred indicator fires on every session here."
            ),
            parameters=(
                _window_spec(
                    SMA_RATIO_WINDOW_DEFAULT,
                    "Sessions in the moving average the close is divided by.",
                ),
            ),
        )
    )
    registry.register(
        IndicatorDefinition(
            key=INDICATOR_KEY_ANNUALISED_VOLATILITY,
            label="Annualised volatility",
            function=indicator_functions.annualised_volatility,
            output_name=INDICATOR_KEY_ANNUALISED_VOLATILITY,
            description=(
                "Standard deviation of daily returns, scaled to a year of trading sessions."
            ),
            default_reading_note=(
                "A reading of 0.30 means roughly thirty percent annualised. It says how "
                "much the symbol moves, never which way."
            ),
            default_caveat_note=(
                "Backward looking over the window and nothing else. A quiet window before "
                "an event reads as a quiet symbol."
            ),
            parameters=(
                _window_spec(
                    VOLATILITY_WINDOW_DEFAULT,
                    "Sessions of daily returns in the standard deviation.",
                ),
                ParameterSpec(
                    name="trading_days_per_year",
                    label="Trading days per year",
                    kind=KIND_INT,
                    default=DEFAULT_TRADING_DAYS_PER_YEAR,
                    description="Sessions per year used to scale the daily figure.",
                    minimum=MINIMUM_TRADING_DAYS_PER_YEAR,
                    maximum=MAXIMUM_TRADING_DAYS_PER_YEAR,
                    warmup_contribution=WARMUP_NONE,
                ),
            ),
        )
    )
