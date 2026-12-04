"""The single place that decides whether a set of windows is legal.

Why the purge applies at both boundaries: a forward-return label with
forward_days = 10 gives the last rows of any period a label computed from the
next period's prices. Purging only the training-to-test boundary leaves the
training-to-validation boundary leaking, which inflates every trial score
equally - and that is worse than inflating one, because it corrupts the very
comparison the hyperparameter search exists to make.

The gap is counted in sessions on the exchange's stored calendar, never in
weekdays: NSE holidays are not derivable from a date. "At least
PURGE_TRADING_DAYS trading days after training_end" means the later period
starts on the Nth session after that end, which leaves N-1 sessions clear
between them.

Every check reads the stored calendar, so each entry point first asks the
calendar to cover the span it is about to judge. Without that, a window in a
year nobody has opened yet fails as "not a trading day" when the truth is only
that the sessions were never fetched.

The purge is also checked against the label horizon, not only against the
window: a forward-return label spanning forward_days bars and entered after
execution_delay_days needs forward_days + execution_delay_days clear sessions
to be fully purged. A purge shorter than that leaks however well the windows
are placed, so it is refused here with both numbers named rather than left as
a note for whoever sets the setting.

The horizon comes from the version under validation, because it is the
version's label that reaches forward: one asking for a twenty-bar forward
return needs twenty-one clear sessions, and the shipped purge of eleven would
leak nine of them. A caller with no version in hand - a split preview, say -
gets the shipped default, which is the most this file can honestly assume.
"""

from __future__ import annotations

from datetime import date, timedelta

from app.constants.errors import (
    DETAIL_KEY_BOUND,
    DETAIL_KEY_DATE,
    DETAIL_KEY_EXCHANGE_KEY,
    DETAIL_KEY_EXECUTION_DELAY_DAYS,
    DETAIL_KEY_FORWARD_DAYS,
    DETAIL_KEY_LABEL_HORIZON_TRADING_DAYS,
    DETAIL_KEY_NEAREST_SESSION,
    DETAIL_KEY_PERIOD,
    DETAIL_KEY_PURGE_TRADING_DAYS,
    DETAIL_KEY_REASON,
    PERIOD_BOUND_END_DATE,
    PERIOD_BOUND_REASON_NOT_A_SESSION,
    PERIOD_BOUND_START_DATE,
    PURGE_REASON_SHORTER_THAN_LABEL_HORIZON,
)
from app.constants.market import ORDERED_PERIODS, PERIOD_TEST, PERIOD_TRAINING, PERIOD_VALIDATION
from app.constants.search import MINIMUM_PERIOD_TRADING_DAYS
from app.domain.labeling.label_horizon import LabelHorizon
from app.exceptions.insufficient_purge_error import InsufficientPurgeError
from app.exceptions.inverted_period_error import InvertedPeriodError
from app.exceptions.non_trading_day_error import NonTradingDayError
from app.exceptions.overlapping_window_error import OverlappingWindowError
from app.exceptions.period_too_short_error import PeriodTooShortError
from app.models.api.period_set import PeriodSet
from app.services.bar_coverage import BarCoverage
from app.services.trading_calendar_service import TradingCalendarService

BOUNDARY_TRAINING_TO_VALIDATION = f"{PERIOD_TRAINING}->{PERIOD_VALIDATION}"
BOUNDARY_VALIDATION_TO_TEST = f"{PERIOD_VALIDATION}->{PERIOD_TEST}"
EARLIER_BOUND = 1
NEAREST_SESSION_LOOKBACK_DAYS = 14
# The horizon a caller that names no version is held to, and the sessions it
# comes to: the shipped forward return plus the shipped execution delay.
SHIPPED_LABEL_HORIZON = LabelHorizon.shipped_default()
LABEL_HORIZON_TRADING_DAYS = SHIPPED_LABEL_HORIZON.trading_days


class WindowValidator:
    def __init__(
        self,
        calendar_service: TradingCalendarService,
        purge_trading_days: int,
        bar_coverage: BarCoverage,
    ) -> None:
        self._calendar_service = calendar_service
        self._purge_trading_days = purge_trading_days
        self._bar_coverage = bar_coverage

    @property
    def purge_trading_days(self) -> int:
        """Read by the period preview, which has to place each period's start
        the same number of sessions after the previous end that this validator
        will demand of it."""
        return self._purge_trading_days

    def validate_version_periods(
        self,
        periods: PeriodSet,
        exchange_key: str,
        label_horizon: LabelHorizon | None = None,
    ) -> None:
        """Checked in order, so the first failure reported is the most
        specific one.

        Overlap is checked before the purge gap. Two windows that intersect
        have a gap of zero, so the purge check would fire first and report
        "too close" for a window that is actually inside another - and
        ERR_WINDOW_OVERLAP is the right error for exactly that case.
        """
        self._assert_purge_covers_label_horizon(label_horizon)
        stored = (PERIOD_TRAINING, PERIOD_VALIDATION)
        self._ensure_calendar(periods, stored)
        for period in stored:
            self._assert_ordered(periods, period, exchange_key)
        for period in stored:
            self._assert_bounds_are_sessions(periods, period, exchange_key)
        self._assert_no_overlap(periods, stored, exchange_key)
        self._assert_purge(
            periods.training_end,
            periods.validation_start,
            BOUNDARY_TRAINING_TO_VALIDATION,
            exchange_key,
        )
        for period in stored:
            self._assert_long_enough(periods, period, exchange_key)

    def validate_test_window(
        self,
        periods: PeriodSet,
        exchange_key: str,
        label_horizon: LabelHorizon | None = None,
    ) -> None:
        """A manual strategy has no stored periods, so only the test window is
        checked; an ML version is additionally purged and non-overlapping
        against both stored periods."""
        self._assert_purge_covers_label_horizon(label_horizon)
        self._ensure_calendar(periods, ORDERED_PERIODS)
        self._assert_ordered(periods, PERIOD_TEST, exchange_key)
        self._assert_bounds_are_sessions(periods, PERIOD_TEST, exchange_key)
        self._assert_long_enough(periods, PERIOD_TEST, exchange_key)
        self._assert_no_overlap(periods, ORDERED_PERIODS, exchange_key)
        self._assert_purge(
            periods.validation_end,
            self._required_bounds(periods, PERIOD_TEST)[0],
            BOUNDARY_VALIDATION_TO_TEST,
            exchange_key,
        )

    def validate_standalone_window(
        self, start_date: date, end_date: date, exchange_key: str
    ) -> None:
        """A manual strategy has no stored periods, so its window is checked
        on its own: ordered, both bounds real sessions, and long enough to
        measure. There is nothing to purge against."""
        if start_date < end_date:
            self._bar_coverage.ensure_calendar_covers(start_date, end_date)
        if end_date <= start_date:
            raise InvertedPeriodError(
                details={
                    "period": PERIOD_TEST,
                    "start_date": str(start_date),
                    "end_date": str(end_date),
                    "exchange_key": exchange_key,
                }
            )
        for bound_name, bound in (
            (PERIOD_BOUND_START_DATE, start_date),
            (PERIOD_BOUND_END_DATE, end_date),
        ):
            if not self._calendar_service.get_trading_days(bound, bound):
                raise NonTradingDayError(
                    details=self._not_a_session_details(
                        PERIOD_TEST, bound_name, bound, exchange_key
                    )
                )
        sessions = len(self._calendar_service.get_trading_days(start_date, end_date))
        if sessions < MINIMUM_PERIOD_TRADING_DAYS:
            raise PeriodTooShortError(
                details={
                    "period": PERIOD_TEST,
                    "trading_days": sessions,
                    "minimum_period_trading_days": MINIMUM_PERIOD_TRADING_DAYS,
                    "exchange_key": exchange_key,
                }
            )

    def _ensure_calendar(self, periods: PeriodSet, period_names: tuple[str, ...]) -> None:
        """Grow the calendar over every period present, from the earliest
        start to the latest end, before any of them is judged. An inverted or
        absent window is left to the checks that report it."""
        bounds = [found for name in period_names if (found := periods.bounds(name)) is not None]
        starts = [start for start, _ in bounds]
        ends = [end for _, end in bounds]
        if not starts:
            return
        earliest, latest = min(starts), max(ends)
        if earliest < latest:
            self._bar_coverage.ensure_calendar_covers(earliest, latest)

    def sessions_after(self, earlier: date, later: date) -> int:
        """How many sessions later than `earlier` the date `later` is, counted
        on the stored calendar."""
        span = self._calendar_service.get_trading_days(earlier, later)
        return max(len(span) - EARLIER_BOUND, 0)

    def _required_bounds(self, periods: PeriodSet, period: str) -> tuple[date, date]:
        bounds = periods.bounds(period)
        if bounds is None:
            raise InvertedPeriodError(details={"period": period, "reason": "missing_dates"})
        return bounds

    def _assert_ordered(self, periods: PeriodSet, period: str, exchange_key: str) -> None:
        start, end = self._required_bounds(periods, period)
        if end <= start:
            raise InvertedPeriodError(
                details={
                    "period": period,
                    "start_date": str(start),
                    "end_date": str(end),
                    "exchange_key": exchange_key,
                }
            )

    def _assert_bounds_are_sessions(
        self, periods: PeriodSet, period: str, exchange_key: str
    ) -> None:
        start, end = self._required_bounds(periods, period)
        for bound_name, bound in (
            (PERIOD_BOUND_START_DATE, start),
            (PERIOD_BOUND_END_DATE, end),
        ):
            if not self._calendar_service.get_trading_days(bound, bound):
                raise NonTradingDayError(
                    details=self._not_a_session_details(period, bound_name, bound, exchange_key)
                )

    def _not_a_session_details(
        self, period: str, bound_name: str, bound: date, exchange_key: str
    ) -> dict[str, str]:
        """The dialect the period planner and the frontend share: the bound
        that failed, why, and the session the user most likely meant."""
        details = {
            DETAIL_KEY_PERIOD: period,
            DETAIL_KEY_BOUND: bound_name,
            DETAIL_KEY_DATE: str(bound),
            DETAIL_KEY_EXCHANGE_KEY: exchange_key,
            DETAIL_KEY_REASON: PERIOD_BOUND_REASON_NOT_A_SESSION,
        }
        nearest = self._nearest_session_on_or_before(bound)
        if nearest is not None:
            details[DETAIL_KEY_NEAREST_SESSION] = str(nearest)
        return details

    def _nearest_session_on_or_before(self, bound: date) -> date | None:
        """Preceding, never following, so suggesting a replacement for an end
        bound can never grow the window. The lookback is bounded: beyond a
        fortnight of closure there is nothing worth suggesting."""
        window = self._calendar_service.get_trading_days(
            bound - timedelta(days=NEAREST_SESSION_LOOKBACK_DAYS), bound
        )
        return window[-1] if window else None

    def _assert_purge_covers_label_horizon(self, label_horizon: LabelHorizon | None) -> None:
        """A purge shorter than the label horizon leaks wherever the windows
        are put: the last label of the earlier period is computed from prices
        the later period owns. Refused before any window is measured, because
        no placement can repair it - only a shorter forward return or a longer
        purge can, and the error names both numbers so the caller can see
        which lever is theirs."""
        horizon = label_horizon if label_horizon is not None else SHIPPED_LABEL_HORIZON
        if self._purge_trading_days >= horizon.trading_days:
            return
        raise InsufficientPurgeError(
            details={
                DETAIL_KEY_REASON: PURGE_REASON_SHORTER_THAN_LABEL_HORIZON,
                DETAIL_KEY_PURGE_TRADING_DAYS: self._purge_trading_days,
                DETAIL_KEY_LABEL_HORIZON_TRADING_DAYS: horizon.trading_days,
                DETAIL_KEY_FORWARD_DAYS: horizon.forward_days,
                DETAIL_KEY_EXECUTION_DELAY_DAYS: horizon.execution_delay_days,
            }
        )

    def _assert_purge(
        self, earlier_end: date, later_start: date, boundary: str, exchange_key: str
    ) -> None:
        gap = self.sessions_after(earlier_end, later_start)
        if gap < self._purge_trading_days:
            raise InsufficientPurgeError(
                details={
                    "boundary": boundary,
                    "trading_days_after": gap,
                    "purge_trading_days": self._purge_trading_days,
                    "earlier_end": str(earlier_end),
                    "later_start": str(later_start),
                    "exchange_key": exchange_key,
                }
            )

    def _assert_no_overlap(
        self, periods: PeriodSet, period_names: tuple[str, ...], exchange_key: str
    ) -> None:
        present = [
            (name, bounds) for name in period_names if (bounds := periods.bounds(name)) is not None
        ]
        for index, (earlier_name, earlier) in enumerate(present):
            for later_name, later in present[index + 1 :]:
                if earlier[0] <= later[1] and later[0] <= earlier[1]:
                    raise OverlappingWindowError(
                        details={
                            "periods": [earlier_name, later_name],
                            earlier_name: [str(earlier[0]), str(earlier[1])],
                            later_name: [str(later[0]), str(later[1])],
                            "exchange_key": exchange_key,
                        }
                    )

    def _assert_long_enough(self, periods: PeriodSet, period: str, exchange_key: str) -> None:
        start, end = self._required_bounds(periods, period)
        sessions = len(self._calendar_service.get_trading_days(start, end))
        if sessions < MINIMUM_PERIOD_TRADING_DAYS:
            raise PeriodTooShortError(
                details={
                    "period": period,
                    "trading_days": sessions,
                    "minimum_period_trading_days": MINIMUM_PERIOD_TRADING_DAYS,
                    "exchange_key": exchange_key,
                }
            )
