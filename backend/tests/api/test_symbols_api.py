"""The symbol universe endpoints (S-8.2)."""

from __future__ import annotations

import httpx
import pytest
from sqlalchemy import Engine, text

from app.constants.errors import (
    ERR_INVALID_SYMBOL_FORMAT,
    ERR_SYMBOL_EXISTS,
    ERR_SYMBOL_IN_USE,
    ERR_UNKNOWN_EXCHANGE,
    ERR_UNKNOWN_SYMBOL,
)
from tests.api.conftest import manual_strategy_body

pytestmark = pytest.mark.integration

SYMBOLS = "/api/symbols"
COVERAGE = "/api/symbols/{symbol_id}/coverage"
STRATEGIES = "/api/strategies"
UNKNOWN_ID = 9_999_999


async def test_a_created_symbol_derives_its_vendor_symbol_from_the_adapter(
    client: httpx.AsyncClient, clean_market_data: None
) -> None:
    response = await client.post(SYMBOLS, json={"symbol": "infy"})

    assert response.status_code == 201
    body = response.json()
    assert body["symbol"] == "INFY"
    assert body["vendor_symbol"] == "INFY.NS"
    assert body["exchange"] == "NSE"
    assert body["instrument_kind"] == "equity"
    assert body["is_active"] is True


async def test_a_duplicate_symbol_is_refused(
    client: httpx.AsyncClient, clean_market_data: None
) -> None:
    await client.post(SYMBOLS, json={"symbol": "INFY"})

    response = await client.post(SYMBOLS, json={"symbol": "INFY"})

    assert response.status_code == 409
    assert response.json()["error_code"] == ERR_SYMBOL_EXISTS


async def test_a_symbol_that_fails_the_adapter_pattern_is_refused(
    client: httpx.AsyncClient, clean_market_data: None
) -> None:
    response = await client.post(SYMBOLS, json={"symbol": "INFY!"})

    assert response.status_code == 422
    assert response.json()["error_code"] == ERR_INVALID_SYMBOL_FORMAT


async def test_an_unregistered_exchange_is_not_found(
    client: httpx.AsyncClient, clean_market_data: None
) -> None:
    response = await client.post(SYMBOLS, json={"symbol": "INFY", "exchange_key": "NOWHERE"})

    assert response.status_code == 404
    assert response.json()["error_code"] == ERR_UNKNOWN_EXCHANGE


async def test_an_unknown_field_is_refused_with_the_offending_key(
    client: httpx.AsyncClient, clean_market_data: None
) -> None:
    response = await client.post(SYMBOLS, json={"symbol": "INFY", "nickname": "x"})

    assert response.status_code == 422
    body = response.json()
    assert body["error_code"] == "ERR_VALIDATION"
    assert any("nickname" in field["loc"] for field in body["details"]["fields"])


async def test_an_empty_required_string_is_refused(
    client: httpx.AsyncClient, clean_market_data: None
) -> None:
    response = await client.post(SYMBOLS, json={"symbol": ""})

    assert response.status_code == 422
    assert response.json()["error_code"] == "ERR_VALIDATION"


async def test_the_list_pages_and_filters(
    client: httpx.AsyncClient, clean_market_data: None
) -> None:
    for symbol in ("AAA", "BBB", "CCC"):
        await client.post(SYMBOLS, json={"symbol": symbol})

    page = await client.get(SYMBOLS, params={"limit": 2, "offset": 1})
    searched = await client.get(SYMBOLS, params={"search": "BB"})

    body = page.json()
    assert body["total"] == 3
    assert body["limit"] == 2
    assert body["offset"] == 1
    assert [item["symbol"] for item in body["items"]] == ["BBB", "CCC"]
    assert [item["symbol"] for item in searched.json()["items"]] == ["BBB"]


async def test_a_symbol_is_deleted_and_then_unknown(
    client: httpx.AsyncClient, clean_market_data: None
) -> None:
    created = await client.post(SYMBOLS, json={"symbol": "INFY"})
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
    client: httpx.AsyncClient, seeded_symbol: int, sessions: list[str], migrated_engine: Engine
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
