"""AC-boot-1, AC-boot-2, AC-boot-3."""

from __future__ import annotations

from collections.abc import Iterator

import httpx
import pytest
from alembic.script import ScriptDirectory
from sqlalchemy import Engine, text

from app.constants.errors import ERR_MIGRATION_PENDING
from app.constants.migrations import ALEMBIC_HEAD_REVISION

pytestmark = pytest.mark.integration

HEALTH_PATH = "/health"
SYMBOLS_PATH = "/api/symbols"
ALLOWED_ORIGIN_HEADER = "access-control-allow-origin"
HOSTILE_ORIGIN = "http://evil.local"


@pytest.fixture
def without_alembic_row(migrated_engine: Engine) -> Iterator[None]:
    with migrated_engine.begin() as connection:
        connection.execute(text("DELETE FROM alembic_version"))
    yield
    with migrated_engine.begin() as connection:
        connection.execute(
            text("INSERT INTO alembic_version (version_num) VALUES (:revision)"),
            {"revision": ALEMBIC_HEAD_REVISION},
        )


async def test_the_head_constant_matches_the_migration_scripts(alembic_config: object) -> None:
    """The constant the endpoint compares against is the scripts' own head, so
    a new migration that forgets to update it fails here."""
    scripts = ScriptDirectory.from_config(alembic_config)  # type: ignore[arg-type]
    assert scripts.get_current_head() == ALEMBIC_HEAD_REVISION


async def test_health_reports_ready_when_migrations_are_at_head(
    client: httpx.AsyncClient, migrated_engine: Engine
) -> None:
    """AC-boot-1."""
    response = await client.get(HEALTH_PATH)

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "database": "ok",
        "alembic_head": ALEMBIC_HEAD_REVISION,
    }


async def test_health_reports_a_pending_migration_when_the_version_row_is_absent(
    client: httpx.AsyncClient, without_alembic_row: None
) -> None:
    """AC-boot-2."""
    response = await client.get(HEALTH_PATH)

    assert response.status_code == 503
    assert response.json()["error_code"] == ERR_MIGRATION_PENDING


async def test_a_foreign_origin_is_not_allowed_and_no_endpoint_needs_a_credential(
    client: httpx.AsyncClient,
) -> None:
    """AC-boot-3."""
    preflight = await client.request(
        "OPTIONS",
        SYMBOLS_PATH,
        headers={"Origin": HOSTILE_ORIGIN, "Access-Control-Request-Method": "GET"},
    )
    unauthenticated = await client.get(SYMBOLS_PATH)

    assert preflight.headers.get(ALLOWED_ORIGIN_HEADER) != HOSTILE_ORIGIN
    assert unauthenticated.status_code == 200


async def test_every_response_carries_the_request_id_it_was_sent(client: httpx.AsyncClient) -> None:
    """S-15.1: the X-Request-Id field is echoed so a log line can be matched
    to the call that produced it."""
    response = await client.get(HEALTH_PATH, headers={"X-Request-Id": "abc-123"})

    assert response.headers["x-request-id"] == "abc-123"
