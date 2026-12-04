"""What the Labels tab's quantiles resolve to in return terms.

The tab shows "Buy quantile 0.67 / Sell quantile 0.33", which hides the only
thing that matters: over an upside-heavy training year those two numbers can
mean a +3.67% bar for a long against a -1.67% bar for a short, and the
asymmetry is invisible until a run has already paid for it.

Three properties are deliberate.

It fits nothing and stores nothing. The thresholds come from the label
builder's own resolve_thresholds, the same call build() labels from, so a
preview cannot drift from what a fit would do.

It never fetches. Availability is decided from count_bars against the
calendar's sessions, exactly as BarFetchPlanner does, because opening the tab
must not pull bars as a side effect. A window that is not stored comes back as
is_available: false with null thresholds, not as an error and not as a fetch.

It does not go through build(). build() refuses a window whose labels are
degenerate - and a window with no sell label is precisely the one whose
thresholds the user needs to look at.
"""

from __future__ import annotations

from datetime import date
from typing import Any, Final

from app.constants.learners import MINIMUM_TRAINING_ROWS
from app.constants.strategies import CONFIG_FIELD_LABEL, CONFIG_FIELD_LABEL_BUILDER_KEY
from app.domain.indicators.parameter_spec import ParameterValue
from app.domain.labeling.threshold_resolving_label_builder import (
    ThresholdResolvingLabelBuilder,
)
from app.models.api.label_threshold_preview_response import LabelThresholdPreviewResponse
from app.models.api.resolved_parameter import ResolvedParameter
from app.models.api.strategy_version_view import StrategyVersionView
from app.repositories.bar_repository import BarRepository
from app.services.trading_calendar_service import TradingCalendarService
from app.services.training_data_builder import DEFAULT_IMPACT, LabelBuilderFactory

PARAMETER_FORWARD_DAYS: Final = "forward_days"
PARAMETER_BUY_QUANTILE: Final = "buy_quantile"
PARAMETER_SELL_QUANTILE: Final = "sell_quantile"

NO_SESSIONS: Final = 0
NO_ROWS: Final = 0
# What the response carries for cost_floor when the version has no builder
# that resolves thresholds at all: there is no round trip to price.
UNRESOLVED_COST_FLOOR: Final = 0.0


class LabelThresholdPreviewService:
    def __init__(
        self,
        bar_repository: BarRepository,
        calendar_service: TradingCalendarService,
        label_builder_factory: LabelBuilderFactory,
    ) -> None:
        self._bar_repository = bar_repository
        self._calendar_service = calendar_service
        self._label_builder_factory = label_builder_factory

    def preview(
        self,
        view: StrategyVersionView,
        forward_days: int | None = None,
        buy_quantile: float | None = None,
        sell_quantile: float | None = None,
        training_start: date | None = None,
        training_end: date | None = None,
    ) -> LabelThresholdPreviewResponse:
        """Every parameter is an override of the version's own stored value, so
        the tab can preview the span and the quantiles currently in the draft
        and still fall back to what the saved version means."""
        start = training_start or view.training_start
        end = training_end or view.training_end
        builder = self._threshold_builder(view, forward_days, buy_quantile, sell_quantile)
        if builder is None:
            return self._unavailable(UNRESOLVED_COST_FLOOR, NO_ROWS, start, end)
        cost_floor = builder.cost_floor(DEFAULT_IMPACT)
        if start is None or end is None or not self._is_window_stored(view.symbol, start, end):
            return self._unavailable(cost_floor, NO_ROWS, start, end)
        prices = self._bar_repository.get_close_series(view.symbol, start, end)
        resolution = builder.resolve_thresholds(prices, DEFAULT_IMPACT)
        if resolution.rows_used < MINIMUM_TRAINING_ROWS:
            return self._unavailable(cost_floor, resolution.rows_used, start, end)
        return LabelThresholdPreviewResponse(
            is_available=True,
            buy_threshold=resolution.buy_threshold,
            sell_threshold=resolution.sell_threshold,
            buy_quantile_value=resolution.buy_quantile_value,
            sell_quantile_value=resolution.sell_quantile_value,
            is_buy_cost_floored=resolution.is_buy_cost_floored,
            is_sell_cost_floored=resolution.is_sell_cost_floored,
            cost_floor=resolution.cost_floor,
            rows_used=resolution.rows_used,
            training_start=start,
            training_end=end,
        )

    def _threshold_builder(
        self,
        view: StrategyVersionView,
        forward_days: int | None,
        buy_quantile: float | None,
        sell_quantile: float | None,
    ) -> ThresholdResolvingLabelBuilder | None:
        """None for a version whose kind labels nothing, and for a rule that
        rewards per bar instead of classifying: neither has a threshold to
        report, and a preview says so rather than refusing."""
        builder_key = self._label_builder_key(view.config)
        if builder_key is None:
            return None
        parameters = self._resolved_values(view.resolved_parameters, builder_key)
        parameters.update(
            self._overrides(forward_days, buy_quantile, sell_quantile),
        )
        builder = self._label_builder_factory(builder_key, parameters)
        if not isinstance(builder, ThresholdResolvingLabelBuilder):
            return None
        return builder

    def _is_window_stored(self, symbol: str, start: date, end: date) -> bool:
        """The no-fetch availability test, as BarFetchPlanner.plan phrases it:
        the stored bar count against the calendar's sessions. count_bars is
        zero for a ticker nobody has ever fetched, so an unknown symbol is
        simply unavailable."""
        sessions = self._calendar_service.get_trading_days(start, end)
        if len(sessions) == NO_SESSIONS:
            return False
        return self._bar_repository.count_bars(symbol, start, end) >= len(sessions)

    @staticmethod
    def _label_builder_key(config: dict[str, Any]) -> str | None:
        label = config.get(CONFIG_FIELD_LABEL)
        if not isinstance(label, dict):
            return None
        key = label.get(CONFIG_FIELD_LABEL_BUILDER_KEY)
        return key if isinstance(key, str) else None

    @staticmethod
    def _overrides(
        forward_days: int | None,
        buy_quantile: float | None,
        sell_quantile: float | None,
    ) -> dict[str, ParameterValue]:
        requested: dict[str, ParameterValue | None] = {
            PARAMETER_FORWARD_DAYS: forward_days,
            PARAMETER_BUY_QUANTILE: buy_quantile,
            PARAMETER_SELL_QUANTILE: sell_quantile,
        }
        return {name: value for name, value in requested.items() if value is not None}

    @staticmethod
    def _resolved_values(
        resolved_parameters: dict[str, Any], owner_key: str
    ) -> dict[str, ParameterValue]:
        """The version's own provenance record, never a catalog default read
        now, for the same reason TrainingDataBuilder reads it that way."""
        owner: dict[str, Any] = resolved_parameters.get(owner_key, {})
        return {
            name: ResolvedParameter.model_validate(entry).value for name, entry in owner.items()
        }

    @staticmethod
    def _unavailable(
        cost_floor: float, rows_used: int, start: date | None, end: date | None
    ) -> LabelThresholdPreviewResponse:
        return LabelThresholdPreviewResponse(
            is_available=False,
            buy_threshold=None,
            sell_threshold=None,
            buy_quantile_value=None,
            sell_quantile_value=None,
            is_buy_cost_floored=False,
            is_sell_cost_floored=False,
            cost_floor=cost_floor,
            rows_used=rows_used,
            training_start=start,
            training_end=end,
        )
