"""Warmup-safe indicator frame construction (S-6.5).

This is the look-ahead-free generalization of the ML4T
build_indicator_frame(..., warmup_calendar_days=120): the warmup is computed
from each parameter's declared contribution instead of being a fixed number,
and it is taken in trading days from the stored calendar rather than in
calendar days, because 120 calendar days is a different number of bars in
every month of the year.
"""

from __future__ import annotations

import math
from datetime import date

import pandas as pd

from app.constants.indicators import MINIMUM_WARMUP_BARS
from app.constants.market import CLOSE_COLUMN
from app.domain.indicators.indicator_registry import IndicatorRegistry
from app.exceptions.calendar_range_error import CalendarRangeError
from app.exceptions.indicator_computation_error import IndicatorComputationError
from app.exceptions.insufficient_warmup_error import InsufficientWarmupError
from app.models.api.resolved_indicator_spec import ResolvedIndicatorSpec
from app.repositories.bar_repository import BarRepository
from app.services.bar_coverage import BarCoverage
from app.services.trading_calendar_service import TradingCalendarService


class IndicatorService:
    def __init__(
        self,
        bar_repository: BarRepository,
        registry: IndicatorRegistry,
        calendar_service: TradingCalendarService,
        warmup_safety_multiplier: float,
        bar_coverage: BarCoverage,
    ) -> None:
        self._bar_repository = bar_repository
        self._registry = registry
        self._calendar_service = calendar_service
        self._warmup_safety_multiplier = warmup_safety_multiplier
        self._bar_coverage = bar_coverage

    def build_indicator_frame(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
        specs: tuple[ResolvedIndicatorSpec, ...],
    ) -> pd.DataFrame:
        warmup_bars = self.warmup_bars(specs)
        # The warmup is what decides how far back this has to reach, so this is
        # the one place that knows the real span: the calendar is grown far
        # enough to shift back over it, and only then are the bars fetched for
        # the span the frame will actually load (R-12 traded away deliberately).
        self._bar_coverage.ensure_calendar_covers(start_date, end_date, warmup_bars)
        load_start = self.warmup_start(start_date, warmup_bars)
        self._bar_coverage.ensure_covered(symbol, load_start, end_date)
        prices = self._bar_repository.get_close_series(symbol, load_start, end_date)
        columns = {spec.column_name: self._compute(spec, prices) for spec in specs}
        frame = pd.DataFrame(columns, index=prices.index)
        evaluation = frame.loc[str(start_date) : str(end_date)]
        self._reject_nulls(evaluation, symbol, warmup_bars)
        return evaluation

    def warmup_bars(self, specs: tuple[ResolvedIndicatorSpec, ...]) -> int:
        """The longest lookback any one indicator needs, padded, and never
        below the floor: a 2-bar window still needs enough history for a
        rolling standard deviation to mean anything."""
        if not specs:
            return MINIMUM_WARMUP_BARS
        longest = max(
            self._registry.get(spec.indicator_key).warmup_bars(spec.resolved) for spec in specs
        )
        padded = math.ceil(self._warmup_safety_multiplier * longest)
        return max(padded, MINIMUM_WARMUP_BARS)

    def warmup_start(self, start_date: date, warmup_bars: int) -> date:
        """The session the frame has to be loaded from to give `start_date` a
        full warmup. Public because the fetch plan has to reach back exactly as
        far as the frame will (S-25.2 G-2); a plan computing its own anchor
        could disagree with the frame and leave the plot short."""
        try:
            return self._calendar_service.shift_trading_days(start_date, -warmup_bars)
        except CalendarRangeError as exhausted:
            raise InsufficientWarmupError(
                details={
                    "start_date": str(start_date),
                    "warmup_bars": warmup_bars,
                    "calendar": exhausted.details,
                }
            ) from exhausted

    def _compute(self, spec: ResolvedIndicatorSpec, prices: pd.Series) -> pd.Series:
        definition = self._registry.get(spec.indicator_key)
        if definition.input_columns != (CLOSE_COLUMN,):
            raise IndicatorComputationError(
                details={
                    "indicator_key": spec.indicator_key,
                    "reason": "multi_column_indicators_are_not_wired",
                    "input_columns": list(definition.input_columns),
                }
            )
        return definition.function(prices, **spec.resolved)

    @staticmethod
    def _reject_nulls(evaluation: pd.DataFrame, symbol: str, warmup_bars: int) -> None:
        """After the warmup slice nothing may be null. A null here means the
        warmup was too short, which would otherwise surface as a silently
        shorter training set."""
        null_counts = evaluation.isna().sum()
        offending = {column: int(count) for column, count in null_counts.items() if count > 0}
        if offending:
            raise IndicatorComputationError(
                details={"symbol": symbol, "warmup_bars": warmup_bars, "null_counts": offending}
            )
