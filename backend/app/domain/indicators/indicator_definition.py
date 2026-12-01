"""A catalog entry for one indicator (S-6.5).

warmup_bars is computed from the declared warmup_contribution of each
parameter, so IndicatorService can size the warmup without knowing what any
indicator computes.

description, default_plot_axis and the two note fields are what the indicator
screens read (S-25.2 G-1). They are seeds, not the truth: the stored
indicator configuration owns the axis and the notes once a version exists, so
editing them in the UI never means editing this file.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

import pandas as pd

from app.constants.indicators import PLOT_AXIS_OSCILLATOR, SPAN_WARMUP_MULTIPLIER
from app.constants.market import CLOSE_COLUMN
from app.domain.indicators.parameter_spec import (
    WARMUP_SPAN,
    WARMUP_WINDOW,
    ParameterSpec,
    ParameterValue,
)

IndicatorFunction = Callable[..., pd.Series]


@dataclass(frozen=True, slots=True)
class IndicatorDefinition:
    key: str
    label: str
    function: IndicatorFunction
    parameters: tuple[ParameterSpec, ...]
    output_name: str
    input_columns: tuple[str, ...] = field(default=(CLOSE_COLUMN,))
    description: str = ""
    default_plot_axis: str = PLOT_AXIS_OSCILLATOR
    default_reading_note: str = ""
    default_caveat_note: str = ""

    def warmup_bars(self, resolved: dict[str, ParameterValue]) -> int:
        """A window parameter contributes its own value; a span parameter
        contributes twice its value, because an exponential average needs
        several spans before its level is independent of where it started.
        A parameter that does not lengthen the lookback contributes nothing."""
        total = 0
        for spec in self.parameters:
            value = resolved.get(spec.name, spec.default)
            if not isinstance(value, int | float):
                continue
            if spec.warmup_contribution == WARMUP_WINDOW:
                total += int(value)
            elif spec.warmup_contribution == WARMUP_SPAN:
                total += SPAN_WARMUP_MULTIPLIER * int(value)
        return total

    def parameter_names(self) -> tuple[str, ...]:
        return tuple(spec.name for spec in self.parameters)
