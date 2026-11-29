"""The single call site that populates IndicatorRegistry (S-24.4).

A new indicator is one function, one definition here and one unit test. The
warmup_contribution of each parameter is the only thing IndicatorService needs
to size a warmup, which is why MACD's fast span declares none: the slow span
and the signal span already dominate the lookback it needs.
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


def _window_spec(default: int, label: str = "Window", name: str = "window") -> ParameterSpec:
    return ParameterSpec(
        name=name,
        label=label,
        kind=KIND_INT,
        default=default,
        minimum=MINIMUM_INDICATOR_WINDOW,
        maximum=MAX_INDICATOR_WINDOW,
        warmup_contribution=WARMUP_WINDOW,
    )


def _span_spec(name: str, label: str, default: int, lengthens_lookback: bool) -> ParameterSpec:
    return ParameterSpec(
        name=name,
        label=label,
        kind=KIND_INT,
        default=default,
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
            parameters=(
                _window_spec(BOLLINGER_WINDOW_DEFAULT),
                ParameterSpec(
                    name="num_std",
                    label="Standard deviations",
                    kind=KIND_FLOAT,
                    default=BOLLINGER_NUM_STD_DEFAULT,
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
            parameters=(
                _window_spec(RSI_WINDOW_DEFAULT),
                ParameterSpec(
                    name="smoothing",
                    label="Smoothing",
                    kind=KIND_ENUM,
                    default=RSI_SMOOTHING_WILDER,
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
            parameters=(_window_spec(MOMENTUM_WINDOW_DEFAULT),),
        )
    )
    registry.register(
        IndicatorDefinition(
            key=INDICATOR_KEY_MACD_HISTOGRAM,
            label="MACD histogram",
            function=indicator_functions.macd_histogram,
            output_name=INDICATOR_KEY_MACD_HISTOGRAM,
            parameters=(
                _span_spec("fast_span", "Fast span", MACD_FAST_SPAN_DEFAULT, False),
                _span_spec("slow_span", "Slow span", MACD_SLOW_SPAN_DEFAULT, True),
                _span_spec("signal_span", "Signal span", MACD_SIGNAL_SPAN_DEFAULT, True),
            ),
        )
    )
    registry.register(
        IndicatorDefinition(
            key=INDICATOR_KEY_PERCENTAGE_PRICE_OSCILLATOR,
            label="Percentage price oscillator",
            function=indicator_functions.percentage_price_oscillator,
            output_name=INDICATOR_KEY_PERCENTAGE_PRICE_OSCILLATOR,
            parameters=(
                _span_spec("fast_span", "Fast span", PPO_FAST_SPAN_DEFAULT, False),
                _span_spec("slow_span", "Slow span", PPO_SLOW_SPAN_DEFAULT, True),
            ),
        )
    )
    registry.register(
        IndicatorDefinition(
            key=INDICATOR_KEY_SIMPLE_MOVING_AVERAGE_RATIO,
            label="Price to moving average ratio",
            function=indicator_functions.simple_moving_average_ratio,
            output_name=INDICATOR_KEY_SIMPLE_MOVING_AVERAGE_RATIO,
            parameters=(_window_spec(SMA_RATIO_WINDOW_DEFAULT),),
        )
    )
    registry.register(
        IndicatorDefinition(
            key=INDICATOR_KEY_ANNUALISED_VOLATILITY,
            label="Annualised volatility",
            function=indicator_functions.annualised_volatility,
            output_name=INDICATOR_KEY_ANNUALISED_VOLATILITY,
            parameters=(
                _window_spec(VOLATILITY_WINDOW_DEFAULT),
                ParameterSpec(
                    name="trading_days_per_year",
                    label="Trading days per year",
                    kind=KIND_INT,
                    default=DEFAULT_TRADING_DAYS_PER_YEAR,
                    minimum=MINIMUM_TRADING_DAYS_PER_YEAR,
                    maximum=MAXIMUM_TRADING_DAYS_PER_YEAR,
                    warmup_contribution=WARMUP_NONE,
                ),
            ),
        )
    )
