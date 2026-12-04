"""Which windows one backtest run covers, and whether it was asked for legally.

One place rather than two: the router has to refuse an illegal request before
any compute is queued, and the orchestrator has to know which windows
to simulate once the job runs. Both ask the same question, so both ask it
here; a second copy would let a run be accepted on one rule and executed on
another.

The shape a version takes is not the caller's choice. A version with stored
training and validation periods is run over named periods, because those are
the windows the model was fitted and selected on. Anything else - a manual
rule set, or an ML version whose periods were never stored - is run over a
plain date range.
"""

from __future__ import annotations

from datetime import date

from app.constants.market import ORDERED_PERIODS, PERIOD_TEST
from app.domain.labeling.label_horizon import LabelHorizon
from app.domain.strategies.strategy_kind_registry import StrategyKindRegistry
from app.exceptions.period_not_applicable_error import PeriodNotApplicableError
from app.exceptions.range_not_applicable_error import RangeNotApplicableError
from app.exceptions.range_required_error import RangeRequiredError
from app.models.api.backtest_request import BacktestRequest
from app.models.api.period_set import PeriodSet
from app.models.api.strategy_version_view import StrategyVersionView
from app.services.window_validator import WindowValidator


class RunWindowResolver:
    def __init__(
        self, window_validator: WindowValidator, strategy_kind_registry: StrategyKindRegistry
    ) -> None:
        self._window_validator = window_validator
        self._strategy_kind_registry = strategy_kind_registry

    def resolve(
        self, view: StrategyVersionView, request: BacktestRequest
    ) -> tuple[tuple[str, tuple[date, date]], ...]:
        """The periods this run covers, in calendar order, each with its
        bounds. Raises before returning anything when the request names a
        window the version cannot supply."""
        if self._takes_named_periods(view):
            return self._named_periods(view, request)
        return self._requested_range(view, request)

    def _takes_named_periods(self, view: StrategyVersionView) -> bool:
        """The stored-periods test is belt as well as braces: version create
        already refuses a kind that requires training without both periods, so
        today it is always true for such a kind. It stays because the columns
        are nullable and a version written before that rule - or by a future
        kind that trains without a stored split - would otherwise be resolved
        against two None windows.
        """
        return (
            self._strategy_kind_registry.get(view.kind).requires_training
            and view.has_stored_periods
        )

    def _requested_range(
        self, view: StrategyVersionView, request: BacktestRequest
    ) -> tuple[tuple[str, tuple[date, date]], ...]:
        """One row, labelled `test`: a version with no stored split has no
        other window to be measured on, and the Runs list prints that label as
        the range it covered."""
        if request.periods is not None:
            raise PeriodNotApplicableError(
                details={
                    "strategy_version_id": view.strategy_version_id,
                    "periods": request.periods,
                    "reason": "version_has_no_stored_periods",
                }
            )
        start_date, end_date = self._required_range(view, request)
        self._window_validator.validate_standalone_window(start_date, end_date, view.exchange_key)
        return ((PERIOD_TEST, (start_date, end_date)),)

    def _named_periods(
        self, view: StrategyVersionView, request: BacktestRequest
    ) -> tuple[tuple[str, tuple[date, date]], ...]:
        selected = tuple(request.periods) if request.periods is not None else ORDERED_PERIODS
        period_set = self._period_set(view, request, is_test_selected=PERIOD_TEST in selected)
        bounds = {period: period_set.bounds(period) for period in selected}
        missing = sorted(period for period, pair in bounds.items() if pair is None)
        if missing:
            raise PeriodNotApplicableError(
                details={"strategy_version_id": view.strategy_version_id, "periods": missing}
            )
        if PERIOD_TEST in selected:
            self._window_validator.validate_test_window(
                period_set,
                view.exchange_key,
                LabelHorizon.for_version(view.config, view.resolved_parameters),
            )
        return tuple(
            (period, pair) for period in ORDERED_PERIODS if (pair := bounds.get(period)) is not None
        )

    def _period_set(
        self, view: StrategyVersionView, request: BacktestRequest, is_test_selected: bool
    ) -> PeriodSet:
        """The range is the test window and nothing else, so it is required
        when the test period is run and refused when it is not: a range that
        changed nothing would read as if it had."""
        if not is_test_selected:
            if request.start_date is not None:
                raise RangeNotApplicableError(
                    details={
                        "strategy_version_id": view.strategy_version_id,
                        "periods": request.periods,
                        "start_date": str(request.start_date),
                        "end_date": str(request.end_date),
                    }
                )
            return view.period_set(None, None)
        start_date, end_date = self._required_range(view, request)
        return view.period_set(start_date, end_date)

    @staticmethod
    def _required_range(view: StrategyVersionView, request: BacktestRequest) -> tuple[date, date]:
        if request.start_date is None or request.end_date is None:
            raise RangeRequiredError(details={"strategy_version_id": view.strategy_version_id})
        return request.start_date, request.end_date
