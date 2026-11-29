"""A catalog entry for one indicator (S-6.5).

warmup_bars is computed from the declared warmup_contribution of each
parameter, so IndicatorService can size the warmup without knowing what any
indicator computes.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

import pandas as pd

from app.constants.indicators import SPAN_WARMUP_MULTIPLIER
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
