"""The three windows of a train/validate/test split, drawn to scale.

The Periods tab needs the dates and the session counts before any version
exists, and `WindowValidator` already decides whether a split is legal but
cannot propose one. This proposes one and then submits it to that same
validator, so a preview the user accepts is a split the version-create path
will accept too - the alternative is a screen that draws a split the next
request refuses.

Indices into the window's own session list rather than repeated calendar
shifts: the purge gap is a count of sessions, so placing a period start
`purge` positions after the previous period's end is the definition, and it
cannot drift from what `WindowValidator.sessions_after` will measure.

The counts are sessions, not bars, so they are the same whatever timeframe the
caller names: the timeframe is carried through to the response only so the
screen can label what it drew. The split itself is a property of the
exchange's calendar, so a preview is the same answer for every ticker on that
venue - but the symbol is not merely decorative: the span is made covered
before it is planned, so naming a year nobody has opened yet is a fetch rather
than a refusal, as everywhere else that reads through BarCoverage. Coverage is
asked for through that seam, so an offline session wired to NullBarCoverage
still gets the honest refusal from `assert_covers` below.
"""

from __future__ import annotations

from bisect import bisect_right
from datetime import date

from app.constants.errors import (
    DETAIL_KEY_BOUND,
    DETAIL_KEY_DATE,
    DETAIL_KEY_EXCHANGE_KEY,
    DETAIL_KEY_NEAREST_SESSION,
    DETAIL_KEY_REASON,
    PERIOD_BOUND_REASON_NOT_A_SESSION,
    PERIOD_BOUND_REASON_OUTSIDE_WINDOW,
    PERIOD_BOUND_TRAINING_END,
    PERIOD_BOUND_VALIDATION_END,
)
from app.constants.periods import SPLIT_KEY_CUSTOM
from app.constants.search import MINIMUM_PERIOD_TRADING_DAYS
from app.exceptions.inverted_period_error import InvertedPeriodError
from app.exceptions.non_trading_day_error import NonTradingDayError
from app.exceptions.period_too_short_error import PeriodTooShortError
from app.models.api.period_set import PeriodSet
from app.models.api.period_set_request import PeriodSetRequest
from app.models.api.period_set_response import PeriodSetResponse
from app.models.api.period_window_response import PeriodWindowResponse
from app.services.bar_coverage import BarCoverage
from app.services.split_allocator import allocate_split_sessions
from app.services.trading_calendar_service import TradingCalendarService
from app.services.window_validator import WindowValidator

FIRST_SESSION_INDEX = 0
INCLUSIVE_END = 1
GAP_COUNT = 2


class PeriodSetPlanner:
    def __init__(
        self,
        calendar_service: TradingCalendarService,
        window_validator: WindowValidator,
        bar_coverage: BarCoverage,
        default_exchange_key: str,
    ) -> None:
        self._calendar_service = calendar_service
        self._window_validator = window_validator
        self._bar_coverage = bar_coverage
        self._default_exchange_key = default_exchange_key

    def plan(self, request: PeriodSetRequest) -> PeriodSetResponse:
        """The span is covered first, then asserted: a split proposed over
        sessions the calendar does not hold would be short at both ends
        without saying so.

        Covering fetches the ticker's own bars as well as the sessions,
        because the preview says how many sessions of this ticker each period
        holds - and because the version this preview is accepted into is
        fitted on those bars. Fetching here rather than at the fit is what
        makes the span the person typed the span they get.
        """
        if request.start_date < request.end_date:
            self._bar_coverage.ensure_covered(request.symbol, request.start_date, request.end_date)
        self._calendar_service.assert_covers(request.start_date, request.end_date)
        sessions = self._calendar_service.get_trading_days(request.start_date, request.end_date)
        exchange_key = request.exchange_key or self._default_exchange_key
        cuts = (
            self._custom_cuts(request, sessions, exchange_key)
            if request.split_key == SPLIT_KEY_CUSTOM
            else self._preset_cuts(request, sessions, exchange_key)
        )
        windows = self._windows(sessions, cuts)
        period_set = self._period_set(windows)
        self._window_validator.validate_version_periods(period_set, exchange_key)
        self._window_validator.validate_test_window(period_set, exchange_key)
        return self._response(request, sessions, windows)

    @property
    def _period_offset(self) -> int:
        """How many index positions a period's start sits after the previous
        period's end. The purge, floored at one position: two periods placed
        at the same index would be an overlap, which the validator checks on
        dates and would refuse. The floor never fires in practice, because a
        purge below the label horizon - zero included - is refused outright,
        both by the settings field and by the validator."""
        return max(self._window_validator.purge_trading_days, INCLUSIVE_END)

    @property
    def _clear_sessions_per_gap(self) -> int:
        """A later period starts ON the offset-th session after the earlier one
        ends, which leaves one fewer session clear between them. Counting the
        offset itself here would hand the three periods two sessions that the
        gaps have already taken."""
        return self._period_offset - INCLUSIVE_END

    def _preset_cuts(
        self, request: PeriodSetRequest, sessions: list[date], exchange_key: str
    ) -> tuple[int, int]:
        """The two interior cut points as indices, from the preset's
        preset.

        The percents divide the sessions that remain after both purge gaps
        are taken out, not the whole window: a 60/20/20 that gave the test
        period 20% minus two gaps would describe a split it did not draw, and
        the test period would shrink as the purge setting grew.
        """
        usable_sessions = len(sessions) - GAP_COUNT * self._clear_sessions_per_gap
        training_sessions, validation_sessions = allocate_split_sessions(
            usable_sessions, request.split_key
        )
        training_end_index = training_sessions - INCLUSIVE_END
        validation_end_index = (
            training_end_index + self._period_offset + validation_sessions - INCLUSIVE_END
        )
        return self._assert_room_for_test(
            training_end_index, validation_end_index, sessions, request, exchange_key
        )

    def _custom_cuts(
        self, request: PeriodSetRequest, sessions: list[date], exchange_key: str
    ) -> tuple[int, int]:
        positions = {session: index for index, session in enumerate(sessions)}
        cuts = []
        for bound_name, cut in (
            (PERIOD_BOUND_TRAINING_END, request.training_end),
            (PERIOD_BOUND_VALIDATION_END, request.validation_end),
        ):
            index = positions.get(cut) if cut is not None else None
            if index is None:
                raise NonTradingDayError(
                    details=self._rejected_cut_details(bound_name, cut, sessions, exchange_key)
                )
            cuts.append(index)
        if cuts[1] <= cuts[0] + self._period_offset:
            raise InvertedPeriodError(
                details={
                    "training_end": str(request.training_end),
                    "validation_end": str(request.validation_end),
                    "purge_trading_days": self._window_validator.purge_trading_days,
                    "exchange_key": exchange_key,
                }
            )
        return self._assert_room_for_test(cuts[0], cuts[1], sessions, request, exchange_key)

    @classmethod
    def _rejected_cut_details(
        cls, bound_name: str, cut: date | None, sessions: list[date], exchange_key: str
    ) -> dict[str, str]:
        """Why the cut was refused, told apart rather than lumped together: a
        Saturday inside the window and a date the window never reached have
        different fixes, and one shared reason sent people looking for missing
        bars when all they had to do was move the date onto a session."""
        details = {
            DETAIL_KEY_BOUND: bound_name,
            DETAIL_KEY_DATE: str(cut),
            DETAIL_KEY_EXCHANGE_KEY: exchange_key,
        }
        if cut is None or cut < sessions[FIRST_SESSION_INDEX] or cut > sessions[-INCLUSIVE_END]:
            return {**details, DETAIL_KEY_REASON: PERIOD_BOUND_REASON_OUTSIDE_WINDOW}
        return {
            **details,
            DETAIL_KEY_REASON: PERIOD_BOUND_REASON_NOT_A_SESSION,
            DETAIL_KEY_NEAREST_SESSION: str(cls._nearest_session_on_or_before(sessions, cut)),
        }

    @staticmethod
    def _nearest_session_on_or_before(sessions: list[date], cut: date) -> date:
        """The session to move an end boundary back to. Preceding rather than
        following, because an end boundary nudged forward would grow the
        window past the date the person typed; the following session is only a
        fallback for a cut that somehow sits before every session held."""
        following_index = bisect_right(sessions, cut)
        if following_index == FIRST_SESSION_INDEX:
            return sessions[FIRST_SESSION_INDEX]
        return sessions[following_index - INCLUSIVE_END]

    def _assert_room_for_test(
        self,
        training_end_index: int,
        validation_end_index: int,
        sessions: list[date],
        request: PeriodSetRequest,
        exchange_key: str,
    ) -> tuple[int, int]:
        """Refused here rather than by the validator, which would report the
        inverted or short window that follows instead of the reason for it: a
        window this short cannot hold three measurable periods and two purge
        gaps whatever the cut points are."""
        offset = self._period_offset
        last_index = len(sessions) - INCLUSIVE_END
        counts = (
            training_end_index + INCLUSIVE_END,
            validation_end_index - (training_end_index + offset) + INCLUSIVE_END,
            last_index - (validation_end_index + offset) + INCLUSIVE_END,
        )
        if min(counts) < MINIMUM_PERIOD_TRADING_DAYS:
            raise PeriodTooShortError(
                details={
                    "split_key": request.split_key,
                    "trading_days": len(sessions),
                    "minimum_period_trading_days": MINIMUM_PERIOD_TRADING_DAYS,
                    "purge_trading_days": self._window_validator.purge_trading_days,
                    "exchange_key": exchange_key,
                    "reason": "the_split_and_its_purge_gaps_do_not_fit_the_window",
                }
            )
        return training_end_index, validation_end_index

    def _windows(
        self, sessions: list[date], cuts: tuple[int, int]
    ) -> tuple[tuple[date, date], tuple[date, date], tuple[date, date]]:
        """The three windows as bounds. Each later period starts the purge gap
        after the previous one ends, which is the one rule the preview exists
        to draw."""
        training_end_index, validation_end_index = cuts
        offset = self._period_offset
        return (
            (sessions[FIRST_SESSION_INDEX], sessions[training_end_index]),
            (sessions[training_end_index + offset], sessions[validation_end_index]),
            (sessions[validation_end_index + offset], sessions[-INCLUSIVE_END]),
        )

    @staticmethod
    def _period_set(
        windows: tuple[tuple[date, date], tuple[date, date], tuple[date, date]],
    ) -> PeriodSet:
        training, validation, test = windows
        return PeriodSet(
            training_start=training[0],
            training_end=training[1],
            validation_start=validation[0],
            validation_end=validation[1],
            test_start=test[0],
            test_end=test[1],
        )

    def _response(
        self,
        request: PeriodSetRequest,
        sessions: list[date],
        windows: tuple[tuple[date, date], tuple[date, date], tuple[date, date]],
    ) -> PeriodSetResponse:
        training, validation, test = windows
        return PeriodSetResponse(
            symbol=request.symbol,
            timeframe=request.timeframe.value,
            start_date=sessions[FIRST_SESSION_INDEX],
            end_date=sessions[-INCLUSIVE_END],
            split_key=request.split_key,
            purge_trading_days=self._window_validator.purge_trading_days,
            session_count=len(sessions),
            training=self._window(training),
            validation=self._window(validation),
            test=self._window(test),
        )

    def _window(self, bounds: tuple[date, date]) -> PeriodWindowResponse:
        start_date, end_date = bounds
        return PeriodWindowResponse(
            start_date=start_date,
            end_date=end_date,
            session_count=len(self._calendar_service.get_trading_days(start_date, end_date)),
        )
