"""The symbol universe endpoints (S-8.2, S-25.2 G-2).

Resolution replaces creation, so the cases that used to post to
POST /api/symbols now post to POST /api/symbols/resolve. The vendor probe is
faked here through the app's own dependency override: FakePriceSourceRepository
is the only mock the test plan permits (S-17), because Yahoo Finance publishes
no sandbox and a real probe would make every case network-dependent.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import date, timedelta

import httpx
import pandas as pd
import pytest
from fastapi import FastAPI
from sqlalchemy import Engine, text

from app.constants.errors import (
    ERR_INVALID_SYMBOL_FORMAT,
    ERR_SYMBOL_IN_USE,
    ERR_UNKNOWN_EXCHANGE,
    ERR_UNKNOWN_SYMBOL,
    ERR_UNKNOWN_VENDOR_SYMBOL,
)
from app.constants.market import PRICE_COLUMNS
from app.dependencies import Dependencies
from app.routers.providers import get_symbol_resolution_service
from app.services.symbol_resolution_service import SymbolResolutionService
from tests.api.conftest import BASE_URL, manual_strategy_body
from tests.support.fake_price_source import FakePriceSourceRepository

pytestmark = pytest.mark.integration

SYMBOLS = "/api/symbols"
RESOLVE = "/api/symbols/resolve"
COVERAGE = "/api/symbols/{symbol_id}/coverage"
STRATEGIES = "/api/strategies"
UNKNOWN_ID = 9_999_999
VENDOR_TICKERS = ("INFY.NS", "AAA.NS", "BBB.NS", "CCC.NS")
PROBE_ROWS = 5
PROBE_PRICE = 100.0
PROBE_VOLUME = 1_000.0
PLAN = "/api/market-data/plan"
DAILY_TIMEFRAME = "1d"
PLAN_START_INDEX = 100
PLAN_END_INDEX = 200
ONE_STRATEGY = 1
TWO_STRATEGIES = 2


def _probe_frame(today: date) -> pd.DataFrame:
    """Any non-empty frame resolves a ticker: the probe asks whether the vendor
    knows the symbol, not what it was worth."""
    index = pd.DatetimeIndex(
        [today - timedelta(days=offset) for offset in reversed(range(PROBE_ROWS))]
    )
    values = {column: [PROBE_PRICE] * PROBE_ROWS for column in PRICE_COLUMNS}
    values["volume"] = [PROBE_VOLUME] * PROBE_ROWS
    return pd.DataFrame(values, index=index)


@pytest.fixture
async def client(
    app: FastAPI, dependencies: Dependencies, clean_market_data: None
) -> AsyncIterator[httpx.AsyncClient]:
    """Replaces the module-level client with one whose resolution service asks
    a fake vendor. Everything else in the graph is the production wiring."""
    today = date.today()
    price_sources = type(dependencies.registries.price_sources)()
    price_sources.register(
        FakePriceSourceRepository({ticker: _probe_frame(today) for ticker in VENDOR_TICKERS})
    )
    app.dependency_overrides[get_symbol_resolution_service] = lambda: SymbolResolutionService(
        symbol_repository=dependencies.symbol_repository,
        exchanges=dependencies.registries.exchanges,
        price_sources=price_sources,
        default_exchange_key=dependencies.settings.default_exchange_key,
        default_vendor_key=dependencies.settings.default_vendor_key,
    )
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url=BASE_URL, timeout=60.0
    ) as resolving_client:
        yield resolving_client
    app.dependency_overrides.clear()


async def test_a_resolved_symbol_derives_its_vendor_symbol_from_the_adapter(
    client: httpx.AsyncClient,
) -> None:
    response = await client.post(RESOLVE, json={"symbol": "infy"})

    assert response.status_code == 200
    body = response.json()
    assert body["symbol"] == "INFY"
    assert body["vendor_symbol"] == "INFY.NS"
    assert body["exchange"] == "NSE"
    assert body["instrument_kind"] == "equity"
    assert body["is_active"] is True


async def test_resolving_a_known_symbol_twice_returns_the_same_row(
    client: httpx.AsyncClient,
) -> None:
    """Idempotent, because the screens call it on every first use of a ticker:
    a second resolve is a read, not a conflict."""
    first = await client.post(RESOLVE, json={"symbol": "INFY"})

    second = await client.post(RESOLVE, json={"symbol": "INFY"})

    assert second.status_code == 200
    assert second.json()["id"] == first.json()["id"]


async def test_a_ticker_the_vendor_does_not_carry_is_not_added(
    client: httpx.AsyncClient,
) -> None:
    """A typo would otherwise put a symbol in the universe that can never be
    fetched, and every later plot of it would fail instead."""
    response = await client.post(RESOLVE, json={"symbol": "GHOST"})

    assert response.status_code == 404
    assert response.json()["error_code"] == ERR_UNKNOWN_VENDOR_SYMBOL
    listed = await client.get(SYMBOLS, params={"search": "GHOST"})
    assert listed.json()["total"] == 0


async def test_a_symbol_that_fails_the_adapter_pattern_is_refused(
    client: httpx.AsyncClient,
) -> None:
    response = await client.post(RESOLVE, json={"symbol": "INFY!"})

    assert response.status_code == 422
    assert response.json()["error_code"] == ERR_INVALID_SYMBOL_FORMAT


async def test_an_unregistered_exchange_is_not_found(client: httpx.AsyncClient) -> None:
    response = await client.post(RESOLVE, json={"symbol": "INFY", "exchange_key": "NOWHERE"})

    assert response.status_code == 404
    assert response.json()["error_code"] == ERR_UNKNOWN_EXCHANGE


async def test_an_unknown_field_is_refused_with_the_offending_key(
    client: httpx.AsyncClient,
) -> None:
    response = await client.post(RESOLVE, json={"symbol": "INFY", "nickname": "x"})

    assert response.status_code == 422
    body = response.json()
    assert body["error_code"] == "ERR_VALIDATION"
    assert any("nickname" in field["loc"] for field in body["details"]["fields"])


async def test_an_empty_required_string_is_refused(client: httpx.AsyncClient) -> None:
    response = await client.post(RESOLVE, json={"symbol": ""})

    assert response.status_code == 422
    assert response.json()["error_code"] == "ERR_VALIDATION"


async def test_the_list_pages_and_filters(client: httpx.AsyncClient) -> None:
    for symbol in ("AAA", "BBB", "CCC"):
        resolved = await client.post(RESOLVE, json={"symbol": symbol})
        assert resolved.status_code == 200

    page = await client.get(SYMBOLS, params={"limit": 2, "offset": 1})
    searched = await client.get(SYMBOLS, params={"search": "BB"})

    body = page.json()
    assert body["total"] == 3
    assert body["limit"] == 2
    assert body["offset"] == 1
    assert [item["symbol"] for item in body["items"]] == ["BBB", "CCC"]
    assert [item["symbol"] for item in searched.json()["items"]] == ["BBB"]


async def test_a_symbol_is_deleted_and_then_unknown(client: httpx.AsyncClient) -> None:
    created = await client.post(RESOLVE, json={"symbol": "INFY"})
    symbol_id = created.json()["id"]

    deleted = await client.delete(f"{SYMBOLS}/{symbol_id}")
    again = await client.delete(f"{SYMBOLS}/{symbol_id}")

    assert deleted.status_code == 204
    assert again.status_code == 404
    assert again.json()["error_code"] == ERR_UNKNOWN_SYMBOL


async def test_a_symbol_a_strategy_references_cannot_be_deleted(
    client: httpx.AsyncClient, seeded_symbol: int
) -> None:
    created = await client.post(
        STRATEGIES, json=manual_strategy_body(seeded_symbol, "holds-the-symbol")
    )
    assert created.status_code == 201

    response = await client.delete(f"{SYMBOLS}/{seeded_symbol}")

    assert response.status_code == 409
    assert response.json()["error_code"] == ERR_SYMBOL_IN_USE


async def test_coverage_reports_the_stored_history(
    client: httpx.AsyncClient, seeded_symbol: int, sessions: list[date], migrated_engine: Engine
) -> None:
    response = await client.get(COVERAGE.format(symbol_id=seeded_symbol))

    assert response.status_code == 200
    body = response.json()
    with migrated_engine.connect() as connection:
        stored = connection.execute(
            text("SELECT count(*) FROM daily_bars WHERE symbol_id = :symbol_id"),
            {"symbol_id": seeded_symbol},
        ).scalar_one()
    assert body["bar_count"] == stored
    assert body["missing_trading_days"] == 0


async def test_coverage_of_an_unknown_symbol_is_not_found(
    client: httpx.AsyncClient, clean_market_data: None
) -> None:
    response = await client.get(COVERAGE.format(symbol_id=UNKNOWN_ID))

    assert response.status_code == 404
    assert response.json()["error_code"] == ERR_UNKNOWN_SYMBOL


async def test_the_list_carries_the_stored_span_and_the_strategy_count(
    client: httpx.AsyncClient, seeded_symbol: int, sessions: list[date], migrated_engine: Engine
) -> None:
    """S-25.2 G-3: the Tickers table's columns come back with the page, not
    one round trip per row."""
    created = await client.post(
        STRATEGIES, json=manual_strategy_body(seeded_symbol, "counts-against-the-symbol")
    )
    assert created.status_code == 201

    listed = await client.get(SYMBOLS, params={"search": "RELIANCE"})

    row = listed.json()["items"][0]
    with migrated_engine.connect() as connection:
        stored = connection.execute(
            text(
                "SELECT min(trade_date), max(trade_date), count(*) "
                "FROM daily_bars WHERE symbol_id = :symbol_id"
            ),
            {"symbol_id": seeded_symbol},
        ).one()
    assert row["first_bar_date"] == stored[0].isoformat()
    assert row["last_bar_date"] == stored[1].isoformat()
    assert row["bar_count"] == stored[2]
    assert row["used_by_strategy_count"] == ONE_STRATEGY


async def test_a_ticker_with_no_bars_reports_an_empty_span(
    client: httpx.AsyncClient,
) -> None:
    """A ticker just resolved into the universe has no bars, and the column is
    blank rather than zero-dated."""
    resolved = await client.post(RESOLVE, json={"symbol": "AAA"})
    assert resolved.status_code == 200

    listed = await client.get(SYMBOLS, params={"search": "AAA"})

    row = listed.json()["items"][0]
    assert row["first_bar_date"] is None
    assert row["last_bar_date"] is None
    assert row["bar_count"] == 0
    assert row["used_by_strategy_count"] == 0
    assert row["last_used_at"] is None


async def test_planning_a_fetch_marks_the_ticker_as_used(
    client: httpx.AsyncClient, seeded_symbol: int, sessions: list[date]
) -> None:
    """ "Last used" is about intent: planning a plot is somebody working with
    the ticker, while listing the table is not."""
    before = await client.get(SYMBOLS, params={"search": "RELIANCE"})
    assert before.json()["items"][0]["last_used_at"] is None

    planned = await client.post(
        PLAN,
        json={
            "symbol": "RELIANCE",
            "timeframe": DAILY_TIMEFRAME,
            "start_date": sessions[PLAN_START_INDEX].isoformat(),
            "end_date": sessions[PLAN_END_INDEX].isoformat(),
        },
    )

    assert planned.status_code == 200
    after = await client.get(SYMBOLS, params={"search": "RELIANCE"})
    assert after.json()["items"][0]["last_used_at"] is not None


async def test_two_strategies_on_one_ticker_are_both_counted(
    client: httpx.AsyncClient, seeded_symbol: int
) -> None:
    """The grouped count, with more than one row in the group."""
    for name in ("first-user", "second-user"):
        created = await client.post(STRATEGIES, json=manual_strategy_body(seeded_symbol, name))
        assert created.status_code == 201

    listed = await client.get(SYMBOLS, params={"search": "RELIANCE"})

    assert listed.json()["items"][0]["used_by_strategy_count"] == TWO_STRATEGIES
