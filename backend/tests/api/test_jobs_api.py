"""The job endpoints and the idempotency rule (S-8.1, S-8.7, AC-job-4)."""

from __future__ import annotations

from datetime import date

import httpx
import pytest

from app.constants.errors import (
    ERR_JOB_ALREADY_LIVE,
    ERR_JOB_NOT_CANCELLABLE,
    ERR_JOB_NOT_FOUND,
    ERR_JOB_NOT_RETRYABLE,
    ERR_UNKNOWN_SYMBOL,
    ERR_VALIDATION,
)
from app.constants.jobs import JOB_STATUS_QUEUED, JOB_TYPE_BAR_FETCH
from app.dependencies import Dependencies
from tests.api.conftest import manual_strategy_body, run_body

pytestmark = pytest.mark.integration

MARKET_DATA_SYNC = "/api/market-data/sync"
CALENDAR_SYNC = "/api/market-data/calendar/sync"
JOBS = "/api/jobs"
UNKNOWN_ID = 9_999_999
IDEMPOTENCY_KEY = "sync-2024"
STRATEGIES = "/api/strategies"
RUNS = "/api/runs"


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
    assert body["job_type"] == JOB_TYPE_BAR_FETCH
    listed = await client.get(JOBS, params={"job_type": JOB_TYPE_BAR_FETCH})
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
    assert response.json()["job_type"] == JOB_TYPE_BAR_FETCH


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


async def test_a_bar_fetch_job_names_its_ticker_and_span(
    client: httpx.AsyncClient, seeded_symbol: int, sessions: list[date]
) -> None:
    """S-25.2 G-6: the Jobs screen prints what each job is about, and a fetch
    carries that in its own payload."""
    accepted = await client.post(MARKET_DATA_SYNC, json=_sync_body(seeded_symbol, sessions))

    listed = await client.get(JOBS)

    row = next(item for item in listed.json()["items"] if item["id"] == accepted.json()["job_id"])
    assert row["subject"] is not None
    assert sessions[0].isoformat() in row["subject"]


async def test_a_version_scoped_job_names_the_strategy_and_the_version(
    client: httpx.AsyncClient, seeded_symbol: int, sessions: list[date]
) -> None:
    created = await client.post(
        STRATEGIES, json=manual_strategy_body(seeded_symbol, "named-in-jobs")
    )
    version_id = created.json()["current_version"]["id"]
    accepted = await client.post(RUNS, json=run_body(version_id, sessions[60], sessions[130]))

    row = await client.get(f"{JOBS}/{accepted.json()['job_id']}")

    assert row.json()["subject"] == "named-in-jobs, RELIANCE v1"


async def test_only_a_failed_job_can_be_retried(
    client: httpx.AsyncClient, seeded_symbol: int, sessions: list[date]
) -> None:
    """A queued job is already waiting and a running one is still going, so a
    retry of either would be a second attempt at something nobody has
    finished."""
    accepted = await client.post(MARKET_DATA_SYNC, json=_sync_body(seeded_symbol, sessions))

    response = await client.post(f"{JOBS}/{accepted.json()['job_id']}/retry")

    assert response.status_code == 409
    assert response.json()["error_code"] == ERR_JOB_NOT_RETRYABLE


async def test_a_failed_job_is_requeued_with_its_payload(
    client: httpx.AsyncClient, dependencies: Dependencies
) -> None:
    queued = dependencies.job_repository.enqueue(JOB_TYPE_BAR_FETCH, {"symbol": "GHOST"}, None)
    dependencies.job_repository.mark_failed(queued.id, "ERR_INTERNAL", "boom")

    response = await client.post(f"{JOBS}/{queued.id}/retry")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == JOB_STATUS_QUEUED
    assert body["error_code"] is None
    assert dependencies.job_repository.get(queued.id).payload == {"symbol": "GHOST"}


async def test_clearing_finished_jobs_leaves_the_queue_alone(
    client: httpx.AsyncClient, dependencies: Dependencies
) -> None:
    waiting = dependencies.job_repository.enqueue(JOB_TYPE_BAR_FETCH, {"symbol": "AAA"}, None)
    finished = dependencies.job_repository.enqueue(JOB_TYPE_BAR_FETCH, {"symbol": "BBB"}, None)
    dependencies.job_repository.mark_succeeded(finished.id, {})

    cleared = await client.delete(JOBS, params={"status": "terminal"})

    assert cleared.status_code == 204
    remaining = await client.get(JOBS)
    assert [item["id"] for item in remaining.json()["items"]] == [waiting.id]


async def test_clearing_anything_but_terminal_is_refused(client: httpx.AsyncClient) -> None:
    response = await client.delete(JOBS, params={"status": "queued"})

    assert response.status_code == 422
    assert response.json()["error_code"] == ERR_VALIDATION


async def test_a_retry_clears_the_last_attempt(
    client: httpx.AsyncClient, dependencies: Dependencies
) -> None:
    """A cancelled-then-failed job must not be cancelled again the moment it
    is claimed, and last attempt's counters beside a fresh queue position
    would read as this attempt's progress."""
    queued = dependencies.job_repository.enqueue(JOB_TYPE_BAR_FETCH, {"symbol_ids": []}, None)
    dependencies.job_repository.update_progress(queued.id, 0.5, {"trials_done": 3})
    dependencies.job_repository.request_cancel(queued.id)
    dependencies.job_repository.mark_failed(queued.id, "ERR_INTERNAL", "boom")

    response = await client.post(f"{JOBS}/{queued.id}/retry")

    body = response.json()
    assert body["status"] == JOB_STATUS_QUEUED
    assert body["cancel_requested"] is False
    assert body["progress_detail"] is None
    assert body["progress"] == 0.0
    assert body["attempt_count"] == 0


async def test_a_retry_blocked_by_a_live_job_on_the_same_key_is_refused(
    client: httpx.AsyncClient, dependencies: Dependencies
) -> None:
    """The queue's unique index covers queued and running rows, so a failed
    job's key can be reused. Requeueing the old row would violate it, which is
    a conflict and not a 500."""
    failed = dependencies.job_repository.enqueue(
        JOB_TYPE_BAR_FETCH, {"symbol_ids": []}, IDEMPOTENCY_KEY
    )
    dependencies.job_repository.mark_failed(failed.id, "ERR_INTERNAL", "boom")
    live = dependencies.job_repository.enqueue(
        JOB_TYPE_BAR_FETCH, {"symbol_ids": []}, IDEMPOTENCY_KEY
    )

    response = await client.post(f"{JOBS}/{failed.id}/retry")

    assert live.id != failed.id
    assert response.status_code == 409
    assert response.json()["error_code"] == ERR_JOB_ALREADY_LIVE


async def test_a_fetch_whose_symbols_were_deleted_is_still_a_fetch(
    client: httpx.AsyncClient, dependencies: Dependencies
) -> None:
    """Named from the payload rather than from what resolved: calling it a
    calendar sync would name the wrong thing."""
    queued = dependencies.job_repository.enqueue(
        JOB_TYPE_BAR_FETCH,
        {"symbol_ids": [UNKNOWN_ID], "start_date": "2024-01-10", "end_date": "2024-03-01"},
        None,
    )

    response = await client.get(f"{JOBS}/{queued.id}")

    subject = response.json()["subject"]
    assert "Trading calendar" not in subject
    assert "2024-01-10" in subject
