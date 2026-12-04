"""Which windows a run covers, and which requests are refused.

The calendar fixture matches test_window_validator's, so a purge gap counted
in weekdays would pass where a gap counted in sessions must fail. The registry
is the real one with the real builtin kinds: `requires_training` is the flag
the resolver branches on, and faking it would fake the branch.
"""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.constants.labeling import (
    LABEL_BUILDER_KEY_FORWARD_RETURN_QUANTILE as LABEL_BUILDER_KEY,
)
from app.constants.market import PERIOD_TEST, PERIOD_TRAINING, PERIOD_VALIDATION
from app.constants.simulation import COST_MODEL_KEY_INDIA_EQUITY
from app.constants.strategies import (
    CONFIG_FIELD_LABEL,
    CONFIG_FIELD_LABEL_BUILDER_KEY,
    STRATEGY_KIND_MANUAL,
    STRATEGY_KIND_ML,
)
from app.domain.exchanges.exchange_settings import ExchangeSettings
from app.domain.exchanges.nse_exchange_adapter import NseExchangeAdapter
from app.domain.labeling.label_horizon import PARAMETER_NAME_FORWARD_DAYS
from app.domain.strategies.builtin_strategy_kinds import register_builtin_strategy_kinds
from app.domain.strategies.strategy_kind_registry import StrategyKindRegistry
from app.exceptions.insufficient_purge_error import InsufficientPurgeError
from app.exceptions.overlapping_window_error import OverlappingWindowError
from app.exceptions.period_not_applicable_error import PeriodNotApplicableError
from app.exceptions.range_not_applicable_error import RangeNotApplicableError
from app.exceptions.range_required_error import RangeRequiredError
from app.models.api.backtest_request import BacktestRequest
from app.models.api.resolved_parameter import PROVENANCE_MANUAL
from app.models.api.strategy_version_view import StrategyVersionView
from app.services.null_bar_coverage import NullBarCoverage
from app.services.run_window_resolver import RunWindowResolver
from app.services.trading_calendar_service import TradingCalendarService
from app.services.window_validator import LABEL_HORIZON_TRADING_DAYS, WindowValidator
from tests.support.fake_bar_repository import FakeBarRepository
from tests.support.fake_price_source import FakePriceSourceRepository

EXCHANGE_KEY = "NSE"
PURGE_TRADING_DAYS = LABEL_HORIZON_TRADING_DAYS
SESSION_COUNT = 600
FIRST_SESSION = date(2020, 1, 1)
STARTING_CAPITAL = Decimal("1000000")
SEED = 7
VERSION_ID = 42
TRAINING_BOUNDS = (0, 100)
VALIDATION_BOUNDS = (111, 200)
TEST_BOUNDS = (211, 300)
OVERLAPPING_TEST_START = 50
LONG_FORWARD_DAYS = 20


def _calendar() -> list[date]:
    sessions: list[date] = []
    cursor = FIRST_SESSION
    while len(sessions) < SESSION_COUNT:
        if cursor.weekday() < 5:
            sessions.append(cursor)
        cursor += timedelta(days=1)
    return sessions


SESSIONS = _calendar()


@pytest.fixture
def resolver() -> RunWindowResolver:
    calendar_service = TradingCalendarService(
        FakeBarRepository(SESSIONS),
        FakePriceSourceRepository({}),
        NseExchangeAdapter(
            ExchangeSettings(
                calendar_source_symbol="^NSEI", benchmark_symbol="^NSEI", trading_days_per_year=252
            )
        ),
    )
    registry = StrategyKindRegistry()
    register_builtin_strategy_kinds(registry)
    return RunWindowResolver(
        WindowValidator(calendar_service, PURGE_TRADING_DAYS, NullBarCoverage()), registry
    )


def _long_label_version() -> tuple[dict[str, object], dict[str, object]]:
    """A stored version whose own forward return reaches past the shipped
    purge: the config names the builder and the resolved record holds the
    value, which is where a run has to read it from."""
    return (
        {CONFIG_FIELD_LABEL: {CONFIG_FIELD_LABEL_BUILDER_KEY: LABEL_BUILDER_KEY}},
        {
            LABEL_BUILDER_KEY: {
                PARAMETER_NAME_FORWARD_DAYS: {
                    "name": PARAMETER_NAME_FORWARD_DAYS,
                    "value": LONG_FORWARD_DAYS,
                    "provenance": PROVENANCE_MANUAL,
                }
            }
        },
    )


def _view(
    kind: str,
    has_stored_periods: bool = True,
    config: dict[str, object] | None = None,
    resolved_parameters: dict[str, object] | None = None,
) -> StrategyVersionView:
    stored = (
        {
            "training_start": SESSIONS[TRAINING_BOUNDS[0]],
            "training_end": SESSIONS[TRAINING_BOUNDS[1]],
            "validation_start": SESSIONS[VALIDATION_BOUNDS[0]],
            "validation_end": SESSIONS[VALIDATION_BOUNDS[1]],
        }
        if has_stored_periods
        else {}
    )
    return StrategyVersionView(
        strategy_version_id=VERSION_ID,
        strategy_id=1,
        version_number=1,
        kind=kind,
        config=config or {},
        resolved_parameters=resolved_parameters or {},
        allow_short=False,
        seed=SEED,
        symbol_id=1,
        symbol="RELIANCE",
        exchange_key=EXCHANGE_KEY,
        exchange_id=1,
        **stored,
    )


def _request(**extra: object) -> BacktestRequest:
    body: dict[str, object] = {
        "strategy_version_id": VERSION_ID,
        "starting_capital": STARTING_CAPITAL,
        "cost_model_key": COST_MODEL_KEY_INDIA_EQUITY,
        "seed": SEED,
    }
    body.update(extra)
    return BacktestRequest.model_validate(body)


def test_a_manual_version_is_run_over_the_requested_range(resolver: RunWindowResolver) -> None:
    windows = resolver.resolve(
        _view(STRATEGY_KIND_MANUAL, has_stored_periods=False),
        _request(start_date=SESSIONS[TEST_BOUNDS[0]], end_date=SESSIONS[TEST_BOUNDS[1]]),
    )

    assert windows == ((PERIOD_TEST, (SESSIONS[TEST_BOUNDS[0]], SESSIONS[TEST_BOUNDS[1]])),)


def test_a_manual_version_asked_for_a_named_period_is_refused(
    resolver: RunWindowResolver,
) -> None:
    """The Build screen for a manual strategy has no period chooser, so a
    named period can only be a caller that mistook the shape."""
    with pytest.raises(PeriodNotApplicableError) as raised:
        resolver.resolve(
            _view(STRATEGY_KIND_MANUAL, has_stored_periods=False),
            _request(
                start_date=SESSIONS[TEST_BOUNDS[0]],
                end_date=SESSIONS[TEST_BOUNDS[1]],
                periods=[PERIOD_TRAINING],
            ),
        )

    assert raised.value.error_code == "ERR_PERIOD_NOT_APPLICABLE"


def test_a_manual_version_with_no_range_is_refused(resolver: RunWindowResolver) -> None:
    with pytest.raises(RangeRequiredError) as raised:
        resolver.resolve(_view(STRATEGY_KIND_MANUAL, has_stored_periods=False), _request())

    assert raised.value.error_code == "ERR_RANGE_REQUIRED"


def test_an_ml_version_runs_only_the_named_periods_in_calendar_order(
    resolver: RunWindowResolver,
) -> None:
    windows = resolver.resolve(
        _view(STRATEGY_KIND_ML),
        _request(periods=[PERIOD_VALIDATION, PERIOD_TRAINING]),
    )

    assert [period for period, _ in windows] == [PERIOD_TRAINING, PERIOD_VALIDATION]
    assert windows[0][1] == (SESSIONS[TRAINING_BOUNDS[0]], SESSIONS[TRAINING_BOUNDS[1]])


def test_an_ml_version_named_without_periods_runs_all_three(
    resolver: RunWindowResolver,
) -> None:
    """The old include_training_period/include_validation_period pair both
    defaulted to true, so an omitted list keeps meaning every period."""
    windows = resolver.resolve(
        _view(STRATEGY_KIND_ML),
        _request(start_date=SESSIONS[TEST_BOUNDS[0]], end_date=SESSIONS[TEST_BOUNDS[1]]),
    )

    assert [period for period, _ in windows] == [PERIOD_TRAINING, PERIOD_VALIDATION, PERIOD_TEST]


def test_a_range_without_the_test_period_is_refused(resolver: RunWindowResolver) -> None:
    """The range is the test window and nothing else: accepting it here would
    silently ignore the dates the caller typed."""
    with pytest.raises(RangeNotApplicableError) as raised:
        resolver.resolve(
            _view(STRATEGY_KIND_ML),
            _request(
                periods=[PERIOD_TRAINING],
                start_date=SESSIONS[TEST_BOUNDS[0]],
                end_date=SESSIONS[TEST_BOUNDS[1]],
            ),
        )

    assert raised.value.error_code == "ERR_RANGE_NOT_APPLICABLE"


def test_the_test_period_without_a_range_is_refused(resolver: RunWindowResolver) -> None:
    with pytest.raises(RangeRequiredError) as raised:
        resolver.resolve(_view(STRATEGY_KIND_ML), _request(periods=[PERIOD_TEST]))

    assert raised.value.error_code == "ERR_RANGE_REQUIRED"


def test_an_ml_version_without_stored_periods_takes_the_range(
    resolver: RunWindowResolver,
) -> None:
    """An ML version whose periods were never stored cannot name one, so it
    falls back to the range shape rather than failing on a missing window."""
    windows = resolver.resolve(
        _view(STRATEGY_KIND_ML, has_stored_periods=False),
        _request(start_date=SESSIONS[TEST_BOUNDS[0]], end_date=SESSIONS[TEST_BOUNDS[1]]),
    )

    assert [period for period, _ in windows] == [PERIOD_TEST]


def test_a_test_range_inside_a_stored_period_is_still_refused(
    resolver: RunWindowResolver,
) -> None:
    """The leak guard survives the reshape: the overlap check reads the new
    field."""
    with pytest.raises(OverlappingWindowError) as raised:
        resolver.resolve(
            _view(STRATEGY_KIND_ML),
            _request(
                start_date=SESSIONS[OVERLAPPING_TEST_START],
                end_date=SESSIONS[TEST_BOUNDS[1]],
            ),
        )

    assert raised.value.error_code == "ERR_WINDOW_OVERLAP"


def test_a_repeated_period_is_refused_by_the_request_itself() -> None:
    """Names and repeats are wrong whatever the kind, so they never reach the
    resolver."""
    with pytest.raises(ValueError, match="twice"):
        _request(periods=[PERIOD_TRAINING, PERIOD_TRAINING])


def test_an_unknown_period_name_is_refused_by_the_request_itself() -> None:
    with pytest.raises(ValueError, match="must be one of"):
        _request(periods=["holdout"])


def test_half_a_range_is_refused_by_the_request_itself() -> None:
    with pytest.raises(ValueError, match="both of"):
        _request(start_date=SESSIONS[TEST_BOUNDS[0]])


def test_a_run_of_a_version_whose_label_out_reaches_the_purge_is_refused(
    resolver: RunWindowResolver,
) -> None:
    """The run path has to apply the version's own horizon, not the shipped
    one: these windows were legal when the version was saved under a shorter
    forward return, and a test window purged by eleven sessions no longer
    clears a label that reaches twenty-one."""
    config, resolved = _long_label_version()

    with pytest.raises(InsufficientPurgeError) as raised:
        resolver.resolve(
            _view(STRATEGY_KIND_ML, config=config, resolved_parameters=resolved),
            _request(start_date=SESSIONS[TEST_BOUNDS[0]], end_date=SESSIONS[TEST_BOUNDS[1]]),
        )

    assert raised.value.details["reason"] == "purge_shorter_than_label_horizon"
    assert raised.value.details["forward_days"] == LONG_FORWARD_DAYS
    assert raised.value.details["purge_trading_days"] == PURGE_TRADING_DAYS
