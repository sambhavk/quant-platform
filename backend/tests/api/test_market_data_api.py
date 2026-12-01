"""GET /api/market-data/bars (S-8.2)."""

from __future__ import annotations

import math
from datetime import date, timedelta

import httpx
import pytest
from sqlalchemy import Engine, text

from app.config.settings import Settings
from app.constants.errors import (
    ERR_CALENDAR_NOT_COVERED,
    ERR_NO_BAR_DATA,
    ERR_UNKNOWN_SYMBOL,
    ERR_VALIDATION,
)
from app.constants.indicators import (
    BOLLINGER_WINDOW_DEFAULT,
    INDICATOR_KEY_BOLLINGER_PERCENT_B,
    MINIMUM_WARMUP_BARS,
)
from app.constants.market import CLOSE_COLUMN, PRICE_COLUMNS
from tests.api.conftest import manual_strategy_body

WARMUP_SAFETY_MULTIPLIER = Settings().warmup_safety_multiplier

UNFETCHED_SYMBOL = "INFY"
PLAN = "/api/market-data/plan"
PERIODS = "/api/market-data/periods"
STRATEGIES = "/api/strategies"
DAILY_TIMEFRAME = "1d"
PLAN_START_INDEX = 100
PLAN_END_INDEX = 200
DRAWN_SESSIONS = PLAN_END_INDEX - PLAN_START_INDEX + 1
# What IndicatorService.warmup_bars works out for the shipped Bollinger
# configuration: the 20-bar window padded by the safety multiplier.
PADDED_BOLLINGER_WARMUP = math.ceil(WARMUP_SAFETY_MULTIPLIER * BOLLINGER_WINDOW_DEFAULT)
BEYOND_CALENDAR_DAYS = 400
PURGE_TRADING_DAYS = Settings().purge_trading_days
SPLIT_WINDOW_SESSIONS = 500
TRAINING_FRACTION_60 = 0.6
VALIDATION_FRACTION_20 = 0.2
# Two purge gaps come out of the window, so the three counts cannot add up to
# the window's own session count. Each gap costs one session fewer than the
# purge, because the later period starts on the purge-th session itself.
PURGED_SESSIONS = 2 * (PURGE_TRADING_DAYS - 1)
CUSTOM_TRAINING_END_INDEX = 150
CUSTOM_VALIDATION_END_INDEX = 250
TOO_SHORT_WINDOW_SESSIONS = 25

pytestmark = pytest.mark.integration

BARS = "/api/market-data/bars"
SEEDED_SYMBOL = "RELIANCE"


async def test_the_stored_bars_are_returned_column_wise(
    client: httpx.AsyncClient, seeded_symbol: int, sessions: list[date]
) -> None:
    response = await client.get(
        BARS,
        params={
            "symbol": SEEDED_SYMBOL,
            "start_date": sessions[10].isoformat(),
            "end_date": sessions[20].isoformat(),
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["symbol"] == SEEDED_SYMBOL
    assert body["dates"][0] == sessions[10].isoformat()
    assert body["dates"][-1] == sessions[20].isoformat()
    assert set(body["columns"]) == set(PRICE_COLUMNS)
    assert len(body["columns"][CLOSE_COLUMN]) == len(body["dates"])


async def test_a_single_requested_column_is_the_only_one_returned(
    client: httpx.AsyncClient, seeded_symbol: int, sessions: list[date]
) -> None:
    response = await client.get(
        BARS,
        params={
            "symbol": SEEDED_SYMBOL,
            "start_date": sessions[10].isoformat(),
            "end_date": sessions[12].isoformat(),
            "columns": [CLOSE_COLUMN],
        },
    )

    assert list(response.json()["columns"]) == [CLOSE_COLUMN]


def _insert_symbol_without_bars(engine: Engine, symbol: str) -> None:
    """Inserted directly rather than resolved: this case is about reading bars
    for a symbol that has none, and routing it through resolution would put a
    vendor probe in a market-data test."""
    with engine.begin() as connection:
        exchange_id = connection.execute(
            text("SELECT id FROM exchanges WHERE key = 'NSE'")
        ).scalar_one()
        connection.execute(
            text(
                "INSERT INTO symbols (symbol, vendor_symbol, exchange_id) "
                "VALUES (:symbol, :vendor_symbol, :exchange_id)"
            ),
            {"symbol": symbol, "vendor_symbol": f"{symbol}.NS", "exchange_id": exchange_id},
        )


async def test_a_symbol_with_no_bars_in_range_is_not_found(
    client: httpx.AsyncClient,
    seeded_symbol: int,
    sessions: list[date],
    migrated_engine: Engine,
) -> None:
    _insert_symbol_without_bars(migrated_engine, UNFETCHED_SYMBOL)

    response = await client.get(
        BARS,
        params={
            "symbol": UNFETCHED_SYMBOL,
            "start_date": sessions[10].isoformat(),
            "end_date": sessions[12].isoformat(),
        },
    )

    assert response.status_code == 404
    assert response.json()["error_code"] == ERR_NO_BAR_DATA


async def test_an_unknown_ticker_is_not_found(
    client: httpx.AsyncClient, seeded_symbol: int, sessions: list[date]
) -> None:
    response = await client.get(
        BARS,
        params={
            "symbol": "NOSUCH",
            "start_date": sessions[10].isoformat(),
            "end_date": sessions[12].isoformat(),
        },
    )

    assert response.status_code == 404
    assert response.json()["error_code"] == ERR_UNKNOWN_SYMBOL


async def test_a_malformed_date_is_refused(
    client: httpx.AsyncClient, seeded_symbol: int, sessions: list[date]
) -> None:
    response = await client.get(
        BARS,
        params={"symbol": SEEDED_SYMBOL, "start_date": "not-a-date", "end_date": "2024-01-01"},
    )

    assert response.status_code == 422
    assert response.json()["error_code"] == ERR_VALIDATION


async def test_a_plan_with_no_indicators_reaches_back_the_warmup_floor(
    client: httpx.AsyncClient, seeded_symbol: int, sessions: list[date]
) -> None:
    """A bare window still needs history: a 2-bar window's rolling standard
    deviation means nothing without it, which is why the floor exists."""
    response = await client.post(
        PLAN,
        json={
            "symbol": SEEDED_SYMBOL,
            "timeframe": DAILY_TIMEFRAME,
            "start_date": sessions[PLAN_START_INDEX].isoformat(),
            "end_date": sessions[PLAN_END_INDEX].isoformat(),
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["warmup_bars"] == MINIMUM_WARMUP_BARS
    assert body["fetch_start"] == sessions[PLAN_START_INDEX - MINIMUM_WARMUP_BARS].isoformat()
    assert body["session_count"] == DRAWN_SESSIONS
    assert body["requested_start"] == sessions[PLAN_START_INDEX].isoformat()
    assert body["timeframe"] == DAILY_TIMEFRAME


async def test_a_plan_whose_span_is_fully_stored_needs_no_fetch(
    client: httpx.AsyncClient, seeded_symbol: int, sessions: list[date]
) -> None:
    """`is_fetch_required: false` is how the plot skips the job entirely, so a
    window the seeded symbol already holds must report it."""
    response = await client.post(
        PLAN,
        json={
            "symbol": SEEDED_SYMBOL,
            "timeframe": DAILY_TIMEFRAME,
            "start_date": sessions[PLAN_START_INDEX].isoformat(),
            "end_date": sessions[PLAN_END_INDEX].isoformat(),
        },
    )

    body = response.json()
    assert body["missing_count"] == 0
    assert body["is_fetch_required"] is False
    assert body["held_count"] == DRAWN_SESSIONS + MINIMUM_WARMUP_BARS


async def test_a_plan_for_a_symbol_with_no_bars_asks_for_every_session(
    client: httpx.AsyncClient, seeded_symbol: int, sessions: list[date], migrated_engine: Engine
) -> None:
    _insert_symbol_without_bars(migrated_engine, UNFETCHED_SYMBOL)

    response = await client.post(
        PLAN,
        json={
            "symbol": UNFETCHED_SYMBOL,
            "timeframe": DAILY_TIMEFRAME,
            "start_date": sessions[PLAN_START_INDEX].isoformat(),
            "end_date": sessions[PLAN_END_INDEX].isoformat(),
        },
    )

    body = response.json()
    assert body["held_count"] == 0
    assert body["missing_count"] == DRAWN_SESSIONS + MINIMUM_WARMUP_BARS
    assert body["is_fetch_required"] is True


async def test_a_plan_naming_an_indicator_configuration_uses_its_warmup(
    client: httpx.AsyncClient,
    seeded_symbol: int,
    sessions: list[date],
    active_indicator_config_ids: dict[str, int],
) -> None:
    """The plan reaches back exactly as far as the indicator frame will, which
    is the padded window and not the window itself: a plan that under-counted
    would enqueue a fetch that still leaves the plot short."""
    response = await client.post(
        PLAN,
        json={
            "symbol": SEEDED_SYMBOL,
            "timeframe": DAILY_TIMEFRAME,
            "start_date": sessions[PLAN_START_INDEX].isoformat(),
            "end_date": sessions[PLAN_END_INDEX].isoformat(),
            "indicator_config_ids": [
                active_indicator_config_ids[INDICATOR_KEY_BOLLINGER_PERCENT_B]
            ],
        },
    )

    body = response.json()
    assert body["warmup_bars"] == PADDED_BOLLINGER_WARMUP
    assert body["fetch_start"] == sessions[PLAN_START_INDEX - PADDED_BOLLINGER_WARMUP].isoformat()


async def test_a_plan_naming_a_strategy_version_uses_the_versions_own_parameters(
    client: httpx.AsyncClient, seeded_symbol: int, sessions: list[date]
) -> None:
    """A run's plan reads the version's stored resolved_parameters, so it
    reaches back exactly as far as that version will when it runs - even after
    the active configuration has moved on (R-9)."""
    created = await client.post(
        STRATEGIES, json=manual_strategy_body(seeded_symbol, "planned-version")
    )
    assert created.status_code == 201
    version_id = created.json()["current_version"]["id"]

    response = await client.post(
        PLAN,
        json={
            "symbol": SEEDED_SYMBOL,
            "timeframe": DAILY_TIMEFRAME,
            "start_date": sessions[PLAN_START_INDEX].isoformat(),
            "end_date": sessions[PLAN_END_INDEX].isoformat(),
            "strategy_version_id": version_id,
        },
    )

    assert response.status_code == 200
    assert response.json()["warmup_bars"] == PADDED_BOLLINGER_WARMUP


async def test_a_plan_naming_both_subjects_is_refused(
    client: httpx.AsyncClient, seeded_symbol: int, sessions: list[date]
) -> None:
    """Two subjects are two different warmups for one question."""
    response = await client.post(
        PLAN,
        json={
            "symbol": SEEDED_SYMBOL,
            "timeframe": DAILY_TIMEFRAME,
            "start_date": sessions[PLAN_START_INDEX].isoformat(),
            "end_date": sessions[PLAN_END_INDEX].isoformat(),
            "indicator_config_ids": [1],
            "strategy_version_id": 1,
        },
    )

    assert response.status_code == 422
    assert response.json()["error_code"] == ERR_VALIDATION


async def test_a_plan_beyond_the_stored_calendar_is_refused(
    client: httpx.AsyncClient, seeded_symbol: int, sessions: list[date]
) -> None:
    """Without the calendar the session counts would be silently low and
    `is_fetch_required: false` would claim nothing needs fetching."""
    response = await client.post(
        PLAN,
        json={
            "symbol": SEEDED_SYMBOL,
            "timeframe": DAILY_TIMEFRAME,
            "start_date": sessions[-1].isoformat(),
            "end_date": (sessions[-1] + timedelta(days=BEYOND_CALENDAR_DAYS)).isoformat(),
        },
    )

    assert response.status_code == 409
    assert response.json()["error_code"] == ERR_CALENDAR_NOT_COVERED


async def test_a_plan_for_an_unsupported_timeframe_is_refused(
    client: httpx.AsyncClient, seeded_symbol: int, sessions: list[date]
) -> None:
    response = await client.post(
        PLAN,
        json={
            "symbol": SEEDED_SYMBOL,
            "timeframe": "1m",
            "start_date": sessions[PLAN_START_INDEX].isoformat(),
            "end_date": sessions[PLAN_END_INDEX].isoformat(),
        },
    )

    assert response.status_code == 422
    assert response.json()["error_code"] == ERR_VALIDATION


def _first_non_session(sessions: list[date]) -> date:
    """A closed day inside the window - the weekend after a cut point - so the
    refusal is about the date not being a session rather than about the date
    being outside the window."""
    stored = set(sessions)
    cursor = sessions[CUSTOM_TRAINING_END_INDEX]
    while cursor in stored:
        cursor += timedelta(days=1)
    return cursor


def _period_body(sessions: list[date], **extra: object) -> dict[str, object]:
    body: dict[str, object] = {
        "symbol": SEEDED_SYMBOL,
        "timeframe": DAILY_TIMEFRAME,
        "start_date": sessions[0].isoformat(),
        "end_date": sessions[SPLIT_WINDOW_SESSIONS - 1].isoformat(),
    }
    body.update(extra)
    return body


async def test_a_preset_split_divides_the_window_by_its_fractions(
    client: httpx.AsyncClient, sessions: list[date]
) -> None:
    """S-25.2 G-4: the Periods tab draws three windows to scale, and the two
    purge gaps are why they do not add up to the window."""
    response = await client.post(PERIODS, json=_period_body(sessions))

    assert response.status_code == 200
    body = response.json()
    assert body["split_key"] == "60_20_20"
    assert body["purge_trading_days"] == PURGE_TRADING_DAYS
    assert body["session_count"] == SPLIT_WINDOW_SESSIONS
    usable = SPLIT_WINDOW_SESSIONS - PURGED_SESSIONS
    assert body["training"]["session_count"] == int(TRAINING_FRACTION_60 * usable)
    assert body["validation"]["session_count"] == int(VALIDATION_FRACTION_20 * usable)
    counted = sum(body[period]["session_count"] for period in ("training", "validation", "test"))
    assert counted == SPLIT_WINDOW_SESSIONS - PURGED_SESSIONS


async def test_each_period_starts_the_purge_gap_after_the_previous_one(
    client: httpx.AsyncClient, sessions: list[date]
) -> None:
    response = await client.post(PERIODS, json=_period_body(sessions))

    body = response.json()
    positions = {session.isoformat(): index for index, session in enumerate(sessions)}
    for earlier, later in (("training", "validation"), ("validation", "test")):
        gap = positions[body[later]["start_date"]] - positions[body[earlier]["end_date"]]
        assert gap == PURGE_TRADING_DAYS


async def test_a_second_preset_moves_the_cuts(
    client: httpx.AsyncClient, sessions: list[date]
) -> None:
    response = await client.post(PERIODS, json=_period_body(sessions, split_key="70_15_15"))

    assert response.status_code == 200
    body = response.json()
    assert body["training"]["session_count"] > int(TRAINING_FRACTION_60 * SPLIT_WINDOW_SESSIONS)


async def test_custom_cuts_are_taken_as_given(
    client: httpx.AsyncClient, sessions: list[date]
) -> None:
    """Custom names the two interior cut points only: the outer bounds are the
    window and each later start is derived from the purge gap."""
    response = await client.post(
        PERIODS,
        json=_period_body(
            sessions,
            split_key="custom",
            training_end=sessions[CUSTOM_TRAINING_END_INDEX].isoformat(),
            validation_end=sessions[CUSTOM_VALIDATION_END_INDEX].isoformat(),
        ),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["training"]["end_date"] == sessions[CUSTOM_TRAINING_END_INDEX].isoformat()
    assert body["validation"]["end_date"] == sessions[CUSTOM_VALIDATION_END_INDEX].isoformat()
    assert (
        body["test"]["start_date"]
        == sessions[CUSTOM_VALIDATION_END_INDEX + PURGE_TRADING_DAYS].isoformat()
    )
    assert body["test"]["end_date"] == sessions[SPLIT_WINDOW_SESSIONS - 1].isoformat()


async def test_a_custom_cut_that_is_not_a_session_is_refused(
    client: httpx.AsyncClient, sessions: list[date]
) -> None:
    response = await client.post(
        PERIODS,
        json=_period_body(
            sessions,
            split_key="custom",
            training_end=_first_non_session(sessions).isoformat(),
            validation_end=sessions[CUSTOM_VALIDATION_END_INDEX].isoformat(),
        ),
    )

    assert response.status_code == 422
    assert response.json()["error_code"] == "ERR_PERIOD_NOT_TRADING_DAY"


async def test_custom_cuts_without_the_custom_key_are_refused(
    client: httpx.AsyncClient, sessions: list[date]
) -> None:
    response = await client.post(
        PERIODS,
        json=_period_body(sessions, training_end=sessions[CUSTOM_TRAINING_END_INDEX].isoformat()),
    )

    assert response.status_code == 422
    assert response.json()["error_code"] == ERR_VALIDATION


async def test_an_unknown_split_key_is_refused(
    client: httpx.AsyncClient, sessions: list[date]
) -> None:
    response = await client.post(PERIODS, json=_period_body(sessions, split_key="90_5_5"))

    assert response.status_code == 422
    assert response.json()["error_code"] == ERR_VALIDATION


async def test_a_window_too_short_for_the_split_is_refused(
    client: httpx.AsyncClient, sessions: list[date]
) -> None:
    """Twenty-five sessions cannot hold three periods and two ten-session
    purge gaps, and the reason says so rather than reporting an inverted
    window."""
    response = await client.post(
        PERIODS,
        json={
            "symbol": SEEDED_SYMBOL,
            "timeframe": DAILY_TIMEFRAME,
            "start_date": sessions[0].isoformat(),
            "end_date": sessions[TOO_SHORT_WINDOW_SESSIONS - 1].isoformat(),
        },
    )

    assert response.status_code == 422
    assert response.json()["error_code"] == "ERR_PERIOD_TOO_SHORT"


async def test_a_window_the_calendar_does_not_cover_is_refused(
    client: httpx.AsyncClient, sessions: list[date]
) -> None:
    response = await client.post(
        PERIODS,
        json={
            "symbol": SEEDED_SYMBOL,
            "timeframe": DAILY_TIMEFRAME,
            "start_date": sessions[0].isoformat(),
            "end_date": (sessions[-1] + timedelta(days=BEYOND_CALENDAR_DAYS)).isoformat(),
        },
    )

    assert response.status_code == 409
    assert response.json()["error_code"] == ERR_CALENDAR_NOT_COVERED


async def test_custom_cuts_in_the_wrong_order_are_refused_as_inverted(
    client: httpx.AsyncClient, sessions: list[date]
) -> None:
    """A validation end before the training end is an inverted cut, not a
    window too short: the reason has to say which mistake was made."""
    response = await client.post(
        PERIODS,
        json=_period_body(
            sessions,
            split_key="custom",
            training_end=sessions[CUSTOM_VALIDATION_END_INDEX].isoformat(),
            validation_end=sessions[CUSTOM_TRAINING_END_INDEX].isoformat(),
        ),
    )

    assert response.status_code == 422
    assert response.json()["error_code"] == "ERR_PERIOD_INVERTED"


async def test_a_validation_cut_inside_the_purge_gap_is_refused_as_inverted(
    client: httpx.AsyncClient, sessions: list[date]
) -> None:
    """The validation period would start after it ended, because its start is
    derived from the purge gap rather than given."""
    response = await client.post(
        PERIODS,
        json=_period_body(
            sessions,
            split_key="custom",
            training_end=sessions[CUSTOM_TRAINING_END_INDEX].isoformat(),
            validation_end=sessions[CUSTOM_TRAINING_END_INDEX + PURGE_TRADING_DAYS - 1].isoformat(),
        ),
    )

    assert response.status_code == 422
    assert response.json()["error_code"] == "ERR_PERIOD_INVERTED"
