"""The job endpoints and the idempotency rule (S-8.1, S-8.7, AC-job-4)."""

from __future__ import annotations

from datetime import date

import httpx
import pytest

from app.constants.errors import (
    ERR_JOB_NOT_CANCELLABLE,
    ERR_JOB_NOT_FOUND,
    ERR_UNKNOWN_SYMBOL,
    ERR_VALIDATION,
)
from app.constants.jobs import JOB_STATUS_QUEUED, JOB_TYPE_MARKET_DATA_SYNC
from app.dependencies import Dependencies

pytestmark = pytest.mark.integration

MARKET_DATA_SYNC = "/api/market-data/sync"
CALENDAR_SYNC = "/api/market-data/calendar/sync"
JOBS = "/api/jobs"
UNKNOWN_ID = 9_999_999
IDEMPOTENCY_KEY = "sync-2024"


def _sync_body(symbol_id: int, sessions: list[date], **extra: object) -> dict[str, object]:
    body: dict[str, object] = {
        "symbol_ids": [symbol_id],
        "start_date": sessions[0].isoformat(),
        "end_date": sessions[10].isoformat(),
    }
    body.update(extra)
    return body


async def test_a_sync_is_accepted_and_appears_in_the_job_list(
    client: httpx.AsyncClient, seeded_symbol: int, sessions: list[date]
) -> None:
    accepted = await client.post(MARKET_DATA_SYNC, json=_sync_body(seeded_symbol, sessions))

    assert accepted.status_code == 202
    body = accepted.json()
    assert body["job_type"] == JOB_TYPE_MARKET_DATA_SYNC
    listed = await client.get(JOBS, params={"job_type": JOB_TYPE_MARKET_DATA_SYNC})
    assert [item["id"] for item in listed.json()["items"]] == [body["job_id"]]
    assert listed.json()["total"] == 1


async def test_a_repeated_idempotency_key_returns_the_same_job(
    client: httpx.AsyncClient, seeded_symbol: int, sessions: list[date]
) -> None:
    """S-8.1: a repeated key while the job is queued or running answers 202
    with the existing job rather than enqueuing a second."""
    first = await client.post(
        MARKET_DATA_SYNC,
        json=_sync_body(seeded_symbol, sessions, idempotency_key=IDEMPOTENCY_KEY),
    )
    second = await client.post(
        MARKET_DATA_SYNC,
        json=_sync_body(seeded_symbol, sessions, idempotency_key=IDEMPOTENCY_KEY),
    )

    assert first.status_code == 202
    assert second.status_code == 202
    assert first.json()["job_id"] == second.json()["job_id"]
    assert (await client.get(JOBS)).json()["total"] == 1


async def test_a_sync_naming_an_unknown_symbol_is_not_found(
    client: httpx.AsyncClient, sessions: list[date]
) -> None:
    response = await client.post(MARKET_DATA_SYNC, json=_sync_body(UNKNOWN_ID, sessions))

    assert response.status_code == 404
    assert response.json()["error_code"] == ERR_UNKNOWN_SYMBOL


async def test_a_sync_with_no_symbols_is_refused(
    client: httpx.AsyncClient, sessions: list[date]
) -> None:
    response = await client.post(
        MARKET_DATA_SYNC,
        json={
            "symbol_ids": [],
            "start_date": sessions[0].isoformat(),
            "end_date": sessions[1].isoformat(),
        },
    )

    assert response.status_code == 422
    assert response.json()["error_code"] == ERR_VALIDATION


async def test_a_calendar_sync_is_accepted(client: httpx.AsyncClient, sessions: list[date]) -> None:
    response = await client.post(
        CALENDAR_SYNC,
        json={"start_date": sessions[0].isoformat(), "end_date": sessions[5].isoformat()},
    )

    assert response.status_code == 202
    assert response.json()["job_type"] == JOB_TYPE_MARKET_DATA_SYNC


async def test_an_unknown_job_is_not_found(
    client: httpx.AsyncClient, clean_market_data: None
) -> None:
    response = await client.get(f"{JOBS}/{UNKNOWN_ID}")

    assert response.status_code == 404
    assert response.json()["error_code"] == ERR_JOB_NOT_FOUND


async def test_cancelling_a_queued_job_marks_it_for_cancellation(
    client: httpx.AsyncClient, seeded_symbol: int, sessions: list[date]
) -> None:
    accepted = await client.post(MARKET_DATA_SYNC, json=_sync_body(seeded_symbol, sessions))
    job_id = accepted.json()["job_id"]

    response = await client.post(f"{JOBS}/{job_id}/cancel")

    assert response.status_code == 200
    body = response.json()
    assert body["cancel_requested"] is True
    # The shipped JobRepository.request_cancel sets the flag and leaves the
    # row queued; the worker turns it into `cancelled` at its next
    # checkpoint (AC-job-3), so the endpoint reports the request, not a
    # terminal status.
    assert body["status"] == JOB_STATUS_QUEUED


async def test_cancelling_a_finished_job_is_refused(
    client: httpx.AsyncClient,
    dependencies: Dependencies,
    seeded_symbol: int,
    sessions: list[date],
) -> None:
    """AC-job-4."""
    accepted = await client.post(MARKET_DATA_SYNC, json=_sync_body(seeded_symbol, sessions))
    job_id = accepted.json()["job_id"]
    dependencies.job_repository.mark_succeeded(job_id, {"symbols": []})

    response = await client.post(f"{JOBS}/{job_id}/cancel")

    assert response.status_code == 409
    assert response.json()["error_code"] == ERR_JOB_NOT_CANCELLABLE
