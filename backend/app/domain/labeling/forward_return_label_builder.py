"""Forward-return quantile labels.

The cost floor is the part worth keeping deliberately: a label is only worth
calling a buy if the move clears a round trip's costs, so the buy threshold is
the greater of the 67th percentile and twice the impact, and the sell
threshold the lesser of the 33rd percentile and minus twice the impact.
Without it, a model learns to chase moves that trading would eat.
"""

from __future__ import annotations

import pandas as pd

from app.constants.labeling import (
    LABEL_BUILDER_KEY_FORWARD_RETURN_QUANTILE,
    LABEL_CASH,
    LABEL_CLASSES,
    LABEL_KIND_CLASS,
    LABEL_LONG,
    LABEL_SHORT,
    MAXIMUM_FORWARD_DAYS,
    MINIMUM_FORWARD_DAYS,
    QUANTILE_MAXIMUM,
    QUANTILE_MINIMUM,
)
from app.constants.learners import (
    DEFAULT_BUY_QUANTILE,
    DEFAULT_FORWARD_DAYS,
    DEFAULT_SELL_QUANTILE,
    MINIMUM_TRAINING_ROWS,
    ROUND_TRIP_TRADE_COUNT,
)
from app.constants.simulation import EXECUTION_DELAY_DAYS
from app.domain.indicators.parameter_spec import (
    KIND_FLOAT,
    KIND_INT,
    WARMUP_NONE,
    ParameterSpec,
)
from app.domain.labeling.label_builder import LabelBuilder
from app.exceptions.degenerate_label_error import DegenerateLabelError
from app.models.api.label_result import LabelResult
from app.models.api.label_threshold_resolution import LabelThresholdResolution


class ForwardReturnLabelBuilder(LabelBuilder):
    def __init__(
        self,
        forward_days: int = DEFAULT_FORWARD_DAYS,
        execution_delay_days: int = EXECUTION_DELAY_DAYS,
        buy_quantile: float = DEFAULT_BUY_QUANTILE,
        sell_quantile: float = DEFAULT_SELL_QUANTILE,
        round_trip_trade_count: int = ROUND_TRIP_TRADE_COUNT,
    ) -> None:
        self._forward_days = forward_days
        self._execution_delay_days = execution_delay_days
        self._buy_quantile = buy_quantile
        self._sell_quantile = sell_quantile
        self._round_trip_trade_count = round_trip_trade_count

    @property
    def key(self) -> str:
        return LABEL_BUILDER_KEY_FORWARD_RETURN_QUANTILE

    @property
    def label_kind(self) -> str:
        return LABEL_KIND_CLASS

    @property
    def parameters(self) -> tuple[ParameterSpec, ...]:
        return (
            ParameterSpec(
                name="forward_days",
                label="Forward days",
                kind=KIND_INT,
                default=DEFAULT_FORWARD_DAYS,
                minimum=MINIMUM_FORWARD_DAYS,
                maximum=MAXIMUM_FORWARD_DAYS,
                warmup_contribution=WARMUP_NONE,
            ),
            ParameterSpec(
                name="buy_quantile",
                label="Buy quantile",
                kind=KIND_FLOAT,
                default=DEFAULT_BUY_QUANTILE,
                minimum=QUANTILE_MINIMUM,
                maximum=QUANTILE_MAXIMUM,
                warmup_contribution=WARMUP_NONE,
            ),
            ParameterSpec(
                name="sell_quantile",
                label="Sell quantile",
                kind=KIND_FLOAT,
                default=DEFAULT_SELL_QUANTILE,
                minimum=QUANTILE_MINIMUM,
                maximum=QUANTILE_MAXIMUM,
                warmup_contribution=WARMUP_NONE,
            ),
        )

    def build(self, prices: pd.Series, impact: float) -> LabelResult:
        resolution = self.resolve_thresholds(prices, impact)
        usable = resolution.forward_return
        self._reject_too_few_rows(usable)
        labels = pd.Series(LABEL_CASH, index=usable.index, dtype=int)
        labels[usable >= resolution.buy_threshold] = LABEL_LONG
        labels[usable <= resolution.sell_threshold] = LABEL_SHORT
        self._reject_missing_class(labels, resolution.buy_threshold, resolution.sell_threshold)
        return LabelResult(
            labels=labels,
            buy_threshold=resolution.buy_threshold,
            sell_threshold=resolution.sell_threshold,
            dropped_rows=resolution.dropped_rows,
        )

    def cost_floor(self, impact: float) -> float:
        """What a round trip costs, and so the smallest move worth labelling."""
        return self._round_trip_trade_count * impact

    def resolve_thresholds(self, prices: pd.Series, impact: float) -> LabelThresholdResolution:
        """The only place the thresholds are computed: build() labels from this
        and the preview endpoint reports it, so a preview cannot drift from
        what a fit would use.

        It deliberately does not reject a short window or a missing label
        class. Those refusals belong to build(), because a window whose labels
        are degenerate still has thresholds worth showing - that is exactly the
        window whose asymmetry the user needs to see.
        """
        forward_return = self._forward_returns(prices)
        usable = forward_return.dropna()
        floor = self.cost_floor(impact)
        buy_quantile_value = float(usable.quantile(self._buy_quantile))
        sell_quantile_value = float(usable.quantile(self._sell_quantile))
        buy_threshold = max(buy_quantile_value, floor)
        sell_threshold = min(sell_quantile_value, -floor)
        return LabelThresholdResolution(
            forward_return=usable,
            dropped_rows=len(forward_return) - len(usable),
            cost_floor=floor,
            buy_quantile_value=buy_quantile_value,
            sell_quantile_value=sell_quantile_value,
            buy_threshold=buy_threshold,
            sell_threshold=sell_threshold,
            is_buy_cost_floored=buy_threshold > buy_quantile_value,
            is_sell_cost_floored=sell_threshold < sell_quantile_value,
        )

    def _forward_returns(self, prices: pd.Series) -> pd.Series:
        """The entry price is one bar after the signal, because a signal read
        from today's close can only be acted on tomorrow."""
        entry = prices.shift(-self._execution_delay_days)
        exit_price = prices.shift(-(self._execution_delay_days + self._forward_days))
        return exit_price / entry - 1

    @staticmethod
    def _reject_too_few_rows(usable: pd.Series) -> None:
        if len(usable) < MINIMUM_TRAINING_ROWS:
            raise DegenerateLabelError(
                details={
                    "usable_rows": len(usable),
                    "minimum_training_rows": MINIMUM_TRAINING_ROWS,
                }
            )

    @staticmethod
    def _reject_missing_class(
        labels: pd.Series, buy_threshold: float, sell_threshold: float
    ) -> None:
        """A window with no sell label trains a model that cannot sell, and it
        would otherwise only show up as a flat equity curve."""
        present = set(labels.unique().tolist())
        missing = [label for label in LABEL_CLASSES if label not in present]
        if missing:
            raise DegenerateLabelError(
                details={
                    "missing_labels": missing,
                    "buy_threshold": buy_threshold,
                    "sell_threshold": sell_threshold,
                    "rows": len(labels),
                }
            )
