"""The System screen's endpoints (S-15.4, S-25.2 G-6).

The two checkers behind these had integration tests and no HTTP surface, so
these cases are about the surface: that the states are reported, that a
deletion is restricted to orphans, and that bars a strategy depends on cannot
be removed.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import httpx
import pytest
from sqlalchemy import Engine, text

from app.constants.errors import (
    ERR_ARTIFACT_NOT_ORPHAN,
    ERR_ARTIFACT_WRITE_IN_FLIGHT,
    ERR_SYMBOL_IN_USE,
    ERR_UNKNOWN_SYMBOL,
)
from app.constants.jobs import JOB_TYPE_MODEL_FIT
from app.constants.learners import ARTIFACT_STATE_ORPHAN
from app.dependencies import Dependencies
from tests.api.conftest import manual_strategy_body

pytestmark = pytest.mark.integration

ARTIFACTS = "/api/system/artifacts"
ARTIFACTS_CHECK = "/api/system/artifacts/check"
ORPHANS = "/api/system/artifacts/orphans"
REGISTRY_CONSISTENCY = "/api/system/registry-consistency"
SYSTEM_BARS = "/api/system/bars"
MARKET_DATA_BARS = "/api/market-data/bars"
STRATEGIES = "/api/strategies"
SEEDED_SYMBOL = "RELIANCE"
ORPHAN_NAME = "orphan.joblib"
ORPHAN_CONTENT = b"not a model"


@pytest.fixture
def orphan_file(settings_model_dir: Path) -> Path:
    """A file in the store that no trained_models row references, which is
    exactly what the reconciliation walk calls an orphan."""
    settings_model_dir.mkdir(parents=True, exist_ok=True)
    path = settings_model_dir / ORPHAN_NAME
    path.write_bytes(ORPHAN_CONTENT)
    return path


async def test_an_empty_store_reconciles(client: httpx.AsyncClient) -> None:
    response = await client.get(ARTIFACTS)

    assert response.status_code == 200
    body = response.json()
    assert body["is_reconciled"] is True
    assert body["entries"] == []
    assert body["total_bytes"] == 0


async def test_an_orphan_file_is_listed_with_its_size(
    client: httpx.AsyncClient, orphan_file: Path
) -> None:
    response = await client.get(ARTIFACTS)

    body = response.json()
    assert body["is_reconciled"] is False
    entry = next(item for item in body["entries"] if item["relative_path"] == ORPHAN_NAME)
    assert entry["state"] == ARTIFACT_STATE_ORPHAN
    assert entry["bytes"] == len(ORPHAN_CONTENT)
    assert entry["trained_model_id"] is None
    assert body["total_bytes"] == len(ORPHAN_CONTENT)


async def test_the_check_re_walks_the_store(client: httpx.AsyncClient, orphan_file: Path) -> None:
    """The same answer, recomputed: the file is removed behind the screen's
    back and the next check notices."""
    before = await client.post(ARTIFACTS_CHECK)
    orphan_file.unlink()

    after = await client.post(ARTIFACTS_CHECK)

    assert before.json()["file_count"] == 1
    assert after.json()["file_count"] == 0
    assert after.json()["is_reconciled"] is True


async def test_an_orphan_is_deleted_and_a_second_delete_is_refused(
    client: httpx.AsyncClient, orphan_file: Path
) -> None:
    deleted = await client.request("DELETE", ORPHANS, json={"relative_path": ORPHAN_NAME})

    again = await client.request("DELETE", ORPHANS, json={"relative_path": ORPHAN_NAME})
    assert deleted.status_code == 204
    assert not orphan_file.exists()
    assert again.status_code == 409
    assert again.json()["error_code"] == ERR_ARTIFACT_NOT_ORPHAN


async def test_a_path_outside_the_store_is_refused(client: httpx.AsyncClient) -> None:
    """Not an orphan, because the walk never saw it: the refusal comes before
    the filesystem is touched at all."""
    response = await client.request("DELETE", ORPHANS, json={"relative_path": "../../etc/passwd"})

    assert response.status_code == 409
    assert response.json()["error_code"] == ERR_ARTIFACT_NOT_ORPHAN


async def test_the_registries_resolve_every_stored_key(
    client: httpx.AsyncClient, seeded_symbol: int
) -> None:
    response = await client.get(REGISTRY_CONSISTENCY)

    assert response.status_code == 200
    body = response.json()
    assert body["is_consistent"] is True
    assert body["unregistered_keys"] == []


async def test_a_stored_key_no_registry_resolves_is_reported(
    client: httpx.AsyncClient, seeded_symbol: int, migrated_engine: Engine
) -> None:
    """A plugin column carries no CHECK by design (S-24.0), so this is the
    only thing that catches a member that was removed while rows still name
    it."""
    with migrated_engine.begin() as connection:
        connection.execute(
            text("UPDATE symbols SET vendor_key = 'gone_vendor' WHERE id = :id"),
            {"id": seeded_symbol},
        )

    response = await client.get(REGISTRY_CONSISTENCY)

    body = response.json()
    assert body["is_consistent"] is False
    assert [one["key"] for one in body["unregistered_keys"]] == ["gone_vendor"]
    assert body["unregistered_keys"][0]["location"] == "symbols.vendor_key"


async def test_the_bar_list_reports_what_each_symbol_holds(
    client: httpx.AsyncClient, seeded_symbol: int, sessions: list[date]
) -> None:
    response = await client.get(SYSTEM_BARS)

    assert response.status_code == 200
    row = next(item for item in response.json()["items"] if item["symbol"] == SEEDED_SYMBOL)
    assert row["session_count"] == len(sessions)
    assert row["estimated_bytes"] > 0
    assert row["first_date"] == sessions[0].isoformat()
    assert row["last_date"] == sessions[-1].isoformat()
    assert row["used_by_strategy_count"] == 0


async def test_bars_a_strategy_depends_on_cannot_be_deleted(
    client: httpx.AsyncClient, seeded_symbol: int, sessions: list[date]
) -> None:
    """Reclaiming space must not break a strategy: every later run of it would
    fail on missing bars."""
    created = await client.post(STRATEGIES, json=manual_strategy_body(seeded_symbol, "needs-bars"))
    assert created.status_code == 201

    response = await client.delete(MARKET_DATA_BARS, params={"symbol": SEEDED_SYMBOL})

    assert response.status_code == 409
    assert response.json()["error_code"] == ERR_SYMBOL_IN_USE


async def test_unreferenced_bars_are_deleted(
    client: httpx.AsyncClient, seeded_symbol: int, sessions: list[date]
) -> None:
    response = await client.delete(MARKET_DATA_BARS, params={"symbol": SEEDED_SYMBOL})

    assert response.status_code == 204
    listed = await client.get(SYSTEM_BARS)
    assert [item["symbol"] for item in listed.json()["items"]] == []


async def test_deleting_bars_of_an_unknown_ticker_is_not_found(
    client: httpx.AsyncClient, clean_market_data: None
) -> None:
    response = await client.delete(MARKET_DATA_BARS, params={"symbol": "GHOST"})

    assert response.status_code == 404
    assert response.json()["error_code"] == ERR_UNKNOWN_SYMBOL


async def test_an_orphan_is_not_deleted_while_a_fit_could_be_writing(
    client: httpx.AsyncClient, orphan_file: Path, dependencies: Dependencies
) -> None:
    """A fit writes its file before inserting the row that references it, so
    during that gap the new artifact looks exactly like an orphan. Deleting it
    then would leave the fit pointing at a file that is gone."""
    dependencies.job_repository.enqueue(JOB_TYPE_MODEL_FIT, {"strategy_version_id": 1}, None)

    response = await client.request("DELETE", ORPHANS, json={"relative_path": ORPHAN_NAME})

    assert response.status_code == 409
    assert response.json()["error_code"] == ERR_ARTIFACT_WRITE_IN_FLIGHT
    assert orphan_file.exists()
