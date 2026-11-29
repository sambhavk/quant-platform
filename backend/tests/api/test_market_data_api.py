"""GET /api/market-data/bars (S-8.2)."""

from __future__ import annotations

from datetime import date

import httpx
import pytest

from app.constants.errors import ERR_NO_BAR_DATA, ERR_UNKNOWN_SYMBOL, ERR_VALIDATION
from app.constants.market import CLOSE_COLUMN, PRICE_COLUMNS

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


async def test_a_symbol_with_no_bars_in_range_is_not_found(
    client: httpx.AsyncClient, seeded_symbol: int, sessions: list[date]
) -> None:
    created = await client.post("/api/symbols", json={"symbol": "INFY"})
    assert created.status_code == 201

    response = await client.get(
        BARS,
        params={
            "symbol": "INFY",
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
