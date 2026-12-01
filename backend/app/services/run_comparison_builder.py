"""Lays several runs on one axis for the Compare screen (S-8.6, S-25.2 G-8).

Two decisions, both of which the screen states outright. The axis: runs cover
different ranges and may be on different tickers, so by default each curve is
laid on its own session ordinals and they start together, rather than on
absolute dates which would draw them side by side. The scale: each curve is
rebased to 100 on its own first session, which is what makes a run of ten lakh
comparable with a run of one crore.

Both are options rather than the only behaviour, because comparing two runs of
the same strategy over the same window is a real case and absolute dates are
the honest axis for it.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from datetime import date
from decimal import Decimal

from app.constants.simulation import (
    COMPARISON_ALIGN_SESSION_ORDINAL,
    COMPARISON_NORMALIZE_INDEX_100,
    FIRST_ORDINAL,
    INDEX_BASE,
)
from app.models.api.backtest_run_row import BacktestRunRow
from app.models.api.equity_point_row import EquityPointRow
from app.models.api.laid_comparison_curves import LaidComparisonCurves
from app.models.api.run_comparison_response import RunComparisonResponse
from app.models.api.run_summary_response import RunSummaryResponse

NO_RUN_ID = 0
NO_POINTS = 0
ValueOf = Callable[[EquityPointRow], Decimal]


class RunComparisonBuilder:
    def build(
        self,
        runs: Sequence[BacktestRunRow],
        curves: Mapping[int, Sequence[EquityPointRow]],
        align: str,
        normalize: str,
    ) -> RunComparisonResponse:
        run_ids = [row.id or NO_RUN_ID for row in runs]
        is_ordinal = align == COMPARISON_ALIGN_SESSION_ORDINAL
        laid = self._by_ordinal(run_ids, curves) if is_ordinal else self._by_date(run_ids, curves)
        if normalize == COMPARISON_NORMALIZE_INDEX_100:
            laid = LaidComparisonCurves(
                series={key: self._rebased(values) for key, values in laid.series.items()},
                benchmark_series={
                    key: self._rebased(values) for key, values in laid.benchmark_series.items()
                },
                dates=laid.dates,
                ordinals=laid.ordinals,
            )
        return RunComparisonResponse(
            runs=[RunSummaryResponse.from_row(row) for row in runs],
            align=align,
            normalize=normalize,
            aligned_dates=laid.dates,
            aligned_ordinals=laid.ordinals,
            series=laid.series,
            benchmark_series=laid.benchmark_series,
        )

    def _by_date(
        self, run_ids: Sequence[int], curves: Mapping[int, Sequence[EquityPointRow]]
    ) -> LaidComparisonCurves:
        """One row per calendar date any run traded on. A run that was not
        running yet is null, and one that has finished carries its last value
        forward, so every series is as long as the axis."""
        axis = sorted({point.trade_date for points in curves.values() for point in points})
        return LaidComparisonCurves(
            series=self._mapped(
                run_ids, curves, lambda points: self._carried(axis, points, _value)
            ),
            benchmark_series=self._mapped(
                run_ids, curves, lambda points: self._carried(axis, points, _benchmark)
            ),
            dates=axis,
        )

    def _by_ordinal(
        self, run_ids: Sequence[int], curves: Mapping[int, Sequence[EquityPointRow]]
    ) -> LaidComparisonCurves:
        """Each run from its own first session, so two runs of different
        lengths start together. The axis is as long as the longest run, and a
        shorter one is null past its end rather than carried forward: a flat
        tail would read as a position held, not as a run that ended."""
        longest = max((len(curves.get(run_id, ())) for run_id in run_ids), default=NO_POINTS)
        axis = list(range(FIRST_ORDINAL, longest + FIRST_ORDINAL))
        return LaidComparisonCurves(
            series=self._mapped(
                run_ids, curves, lambda points: self._padded(points, longest, _value)
            ),
            benchmark_series=self._mapped(
                run_ids, curves, lambda points: self._padded(points, longest, _benchmark)
            ),
            ordinals=axis,
        )

    @staticmethod
    def _mapped(
        run_ids: Sequence[int],
        curves: Mapping[int, Sequence[EquityPointRow]],
        lay: Callable[[Sequence[EquityPointRow]], list[float | None]],
    ) -> dict[str, list[float | None]]:
        """Keyed by run id as a string, because a JSON object has no integer
        keys and the client reads these beside the run rows."""
        return {str(run_id): lay(curves.get(run_id, ())) for run_id in run_ids}

    @staticmethod
    def _carried(
        axis: Sequence[date], points: Sequence[EquityPointRow], value_of: ValueOf
    ) -> list[float | None]:
        by_date = {point.trade_date: float(value_of(point)) for point in points}
        values: list[float | None] = []
        carried: float | None = None
        for trade_date in axis:
            carried = by_date.get(trade_date, carried)
            values.append(carried)
        return values

    @staticmethod
    def _padded(
        points: Sequence[EquityPointRow], length: int, value_of: ValueOf
    ) -> list[float | None]:
        padded: list[float | None] = [float(value_of(point)) for point in points]
        padded.extend([None] * (length - len(padded)))
        return padded

    @staticmethod
    def _rebased(values: Sequence[float | None]) -> list[float | None]:
        """Rebased on the curve's own first known value, so a run that starts
        later still starts at 100. A curve whose first known value is zero
        cannot be rebased on it and is returned untouched, rather than divided
        by zero or rebased on some later point that is not its first session.
        """
        first = next((value for value in values if value is not None), None)
        if not first:
            return list(values)
        return [None if value is None else value / first * INDEX_BASE for value in values]


def _value(point: EquityPointRow) -> Decimal:
    return point.portfolio_value


def _benchmark(point: EquityPointRow) -> Decimal:
    return point.benchmark_value
