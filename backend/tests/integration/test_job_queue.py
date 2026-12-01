"""S-6.18 against a real Postgres. The handlers are test handlers that sleep,
raise or check cancellation: the unit under test is the claim, heartbeat and
cancel protocol, not the work (S-17)."""

from __future__ import annotations

import threading
import time
from typing import Any

import pytest
from pydantic import BaseModel
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.constants.jobs import JOB_TYPE_BACKTEST
from app.exceptions.degenerate_label_error import DegenerateLabelError
from app.exceptions.job_cancelled_error import JobCancelledError
from app.exceptions.job_not_cancellable_error import JobNotCancellableError
from app.exceptions.job_not_found_error import JobNotFoundError
from app.repositories.postgres_job_repository import PostgresJobRepository
from app.services.job_handler import JobHandler
from app.services.job_handler_registry import JobHandlerRegistry
from app.services.job_worker import JobWorker
from app.services.progress_reporter import ProgressReporter

pytestmark = pytest.mark.integration

WORKER_ID = "worker-1"
SECOND_WORKER_ID = "worker-2"
POLL_INTERVAL = 0.01
HEARTBEAT_INTERVAL = 0.05
HEARTBEAT_TIMEOUT = 60
JOB_TIMEOUT = 5
MAX_ATTEMPTS = 3
QUEUE_SIZE = 10
RUN_IDS = [1, 2]


class EmptyPayload(BaseModel):
    pass


class SucceedingHandler(JobHandler):
    @property
    def job_type(self) -> str:
        return JOB_TYPE_BACKTEST

    @property
    def payload_model(self) -> type[BaseModel]:
        return EmptyPayload

    def execute(
        self, payload: dict[str, Any], progress: ProgressReporter, job_id: int
    ) -> dict[str, Any]:
        del job_id
        del payload
        progress.report(0.5)
        return {"run_ids": RUN_IDS}


class RaisingHandler(SucceedingHandler):
    def execute(
        self, payload: dict[str, Any], progress: ProgressReporter, job_id: int
    ) -> dict[str, Any]:
        del job_id
        del payload, progress
        raise DegenerateLabelError(details={"missing_labels": [-1]})


class ExplodingHandler(SucceedingHandler):
    def execute(
        self, payload: dict[str, Any], progress: ProgressReporter, job_id: int
    ) -> dict[str, Any]:
        del job_id
        del payload, progress
        raise ZeroDivisionError("a bug, not a domain error")


class CancellingHandler(SucceedingHandler):
    def execute(
        self, payload: dict[str, Any], progress: ProgressReporter, job_id: int
    ) -> dict[str, Any]:
        del job_id
        del payload
        progress.raise_if_cancelled()
        return {"run_ids": RUN_IDS}


class SlowHandler(SucceedingHandler):
    def __init__(self, seconds: float) -> None:
        self._seconds = seconds

    def execute(
        self, payload: dict[str, Any], progress: ProgressReporter, job_id: int
    ) -> dict[str, Any]:
        del job_id
        del payload, progress
        time.sleep(self._seconds)
        return {"run_ids": RUN_IDS}


@pytest.fixture
def job_repository(session_factory: sessionmaker[Session]) -> PostgresJobRepository:
    return PostgresJobRepository(session_factory)


@pytest.fixture(autouse=True)
def clean_jobs(migrated_engine: Engine) -> None:
    with migrated_engine.begin() as connection:
        connection.execute(text("DELETE FROM jobs"))


def _worker(
    job_repository: PostgresJobRepository,
    handler: JobHandler,
    worker_id: str = WORKER_ID,
    job_timeout_seconds: int = JOB_TIMEOUT,
) -> JobWorker:
    registry = JobHandlerRegistry()
    registry.register(handler)
    return JobWorker(
        job_repository=job_repository,
        handler_registry=registry,
        job_types=(JOB_TYPE_BACKTEST,),
        poll_interval_seconds=POLL_INTERVAL,
        heartbeat_interval_seconds=HEARTBEAT_INTERVAL,
        heartbeat_timeout_seconds=HEARTBEAT_TIMEOUT,
        job_timeout_seconds=job_timeout_seconds,
        max_job_attempts=MAX_ATTEMPTS,
        worker_id=worker_id,
    )


def test_a_claimed_job_reaches_succeeded_with_its_result(
    job_repository: PostgresJobRepository,
) -> None:
    """AC-job-1."""
    enqueued = job_repository.enqueue(JOB_TYPE_BACKTEST, {}, None)

    assert _worker(job_repository, SucceedingHandler()).run_once() is True

    finished = job_repository.get(enqueued.id)
    assert finished.status == "succeeded"
    assert finished.progress == 1.0
    assert finished.result == {"run_ids": RUN_IDS}
    assert finished.finished_at is not None
    assert finished.worker_id == WORKER_ID


def test_an_empty_queue_claims_nothing(job_repository: PostgresJobRepository) -> None:
    assert _worker(job_repository, SucceedingHandler()).run_once() is False


def test_a_domain_error_is_recorded_with_its_own_code(
    job_repository: PostgresJobRepository,
) -> None:
    """AC-job-2: the user needs the code that describes the cause, not a
    generic failure."""
    enqueued = job_repository.enqueue(JOB_TYPE_BACKTEST, {}, None)

    _worker(job_repository, RaisingHandler()).run_once()

    failed = job_repository.get(enqueued.id)
    assert failed.status == "failed"
    assert failed.error_code == "ERR_DEGENERATE_LABELS"
    assert failed.error_message


def test_an_unexpected_exception_is_recorded_as_internal_with_its_traceback(
    job_repository: PostgresJobRepository,
) -> None:
    enqueued = job_repository.enqueue(JOB_TYPE_BACKTEST, {}, None)

    _worker(job_repository, ExplodingHandler()).run_once()

    failed = job_repository.get(enqueued.id)
    assert failed.error_code == "ERR_INTERNAL"
    assert "ZeroDivisionError" in (failed.error_message or "")


def test_a_cancelled_job_ends_cancelled(job_repository: PostgresJobRepository) -> None:
    """AC-job-3."""
    enqueued = job_repository.enqueue(JOB_TYPE_BACKTEST, {}, None)
    job_repository.request_cancel(enqueued.id)

    _worker(job_repository, CancellingHandler()).run_once()

    cancelled = job_repository.get(enqueued.id)
    assert cancelled.status == "cancelled"
    assert cancelled.finished_at is not None


def test_cancelling_a_finished_job_is_rejected(
    job_repository: PostgresJobRepository,
) -> None:
    """AC-job-4 at the repository boundary; the HTTP half is a router case."""
    enqueued = job_repository.enqueue(JOB_TYPE_BACKTEST, {}, None)
    _worker(job_repository, SucceedingHandler()).run_once()

    with pytest.raises(JobNotCancellableError) as raised:
        job_repository.request_cancel(enqueued.id)

    assert raised.value.http_status == 409
    assert raised.value.details["status"] == "succeeded"


def test_an_unknown_job_is_a_typed_error(job_repository: PostgresJobRepository) -> None:
    with pytest.raises(JobNotFoundError):
        job_repository.get(999_999)


def test_an_idempotency_key_returns_the_live_job_instead_of_a_second(
    job_repository: PostgresJobRepository,
) -> None:
    first = job_repository.enqueue(JOB_TYPE_BACKTEST, {"symbol_id": 1}, "sync-2024")
    second = job_repository.enqueue(JOB_TYPE_BACKTEST, {"symbol_id": 1}, "sync-2024")

    assert second.id == first.id


def test_the_same_key_enqueues_again_once_the_first_has_finished(
    job_repository: PostgresJobRepository,
) -> None:
    """The index is partial on queued and running, so a completed job does not
    block the same work being asked for later."""
    first = job_repository.enqueue(JOB_TYPE_BACKTEST, {}, "sync-2024")
    _worker(job_repository, SucceedingHandler()).run_once()

    second = job_repository.enqueue(JOB_TYPE_BACKTEST, {}, "sync-2024")

    assert second.id != first.id


def test_a_stale_running_job_returns_to_the_queue(
    job_repository: PostgresJobRepository, migrated_engine: Engine
) -> None:
    enqueued = job_repository.enqueue(JOB_TYPE_BACKTEST, {}, None)
    claimed = job_repository.claim_next(WORKER_ID, (JOB_TYPE_BACKTEST,))
    assert claimed is not None
    with migrated_engine.begin() as connection:
        connection.execute(
            text("UPDATE jobs SET heartbeat_at = now() - interval '10 minutes' WHERE id = :id"),
            {"id": enqueued.id},
        )

    released = job_repository.release_stale(HEARTBEAT_TIMEOUT, MAX_ATTEMPTS)

    assert released == 1
    assert job_repository.get(enqueued.id).status == "queued"


def test_a_stale_job_out_of_attempts_is_abandoned_rather_than_requeued_for_ever(
    job_repository: PostgresJobRepository, migrated_engine: Engine
) -> None:
    enqueued = job_repository.enqueue(JOB_TYPE_BACKTEST, {}, None)
    with migrated_engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE jobs SET status = 'running', attempt_count = :attempts, "
                "heartbeat_at = now() - interval '10 minutes' WHERE id = :id"
            ),
            {"id": enqueued.id, "attempts": MAX_ATTEMPTS},
        )

    job_repository.release_stale(HEARTBEAT_TIMEOUT, MAX_ATTEMPTS)

    abandoned = job_repository.get(enqueued.id)
    assert abandoned.status == "failed"
    assert abandoned.error_code == "ERR_JOB_ABANDONED"


def test_two_workers_draining_one_queue_run_every_job_exactly_once(
    job_repository: PostgresJobRepository, migrated_engine: Engine
) -> None:
    """AC-job-5. This is what FOR UPDATE SKIP LOCKED buys: a row another
    worker is claiming is skipped, not waited on, so no job runs twice."""
    for _ in range(QUEUE_SIZE):
        job_repository.enqueue(JOB_TYPE_BACKTEST, {}, None)
    workers = [
        _worker(job_repository, SlowHandler(0.01), WORKER_ID),
        _worker(job_repository, SlowHandler(0.01), SECOND_WORKER_ID),
    ]

    def drain(worker: JobWorker) -> None:
        while worker.run_once():
            pass

    threads = [threading.Thread(target=drain, args=(worker,)) for worker in workers]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)

    with migrated_engine.connect() as connection:
        rows = connection.execute(text("SELECT status, attempt_count, worker_id FROM jobs")).all()
    assert len(rows) == QUEUE_SIZE
    assert {row.status for row in rows} == {"succeeded"}
    assert max(row.attempt_count for row in rows) == 1
    assert {row.worker_id for row in rows} <= {WORKER_ID, SECOND_WORKER_ID}


def test_a_job_over_its_timeout_is_failed_rather_than_left_running(
    job_repository: PostgresJobRepository,
) -> None:
    """JOB_TIMEOUT_SECONDS has to bound the compute, not just the reported
    duration, which is why the worker raises into the handler's own thread."""
    enqueued = job_repository.enqueue(JOB_TYPE_BACKTEST, {}, None)

    _worker(job_repository, SlowHandler(3.0), job_timeout_seconds=1).run_once()

    timed_out = job_repository.get(enqueued.id)
    assert timed_out.status == "failed"
    assert timed_out.error_code == "ERR_INTERNAL"
    assert "timeout" in (timed_out.error_message or "").lower()


def test_a_handler_whose_payload_does_not_validate_fails_before_the_work(
    job_repository: PostgresJobRepository,
) -> None:
    class StrictPayload(BaseModel):
        symbol_id: int

    class StrictHandler(SucceedingHandler):
        @property
        def payload_model(self) -> type[BaseModel]:
            return StrictPayload

    enqueued = job_repository.enqueue(JOB_TYPE_BACKTEST, {"wrong": "field"}, None)

    _worker(job_repository, StrictHandler()).run_once()

    assert job_repository.get(enqueued.id).status == "failed"


def test_cancellation_mid_run_is_seen_at_the_next_checkpoint(
    job_repository: PostgresJobRepository,
) -> None:
    enqueued = job_repository.enqueue(JOB_TYPE_BACKTEST, {}, None)

    class CheckpointingHandler(SucceedingHandler):
        def execute(
            self, payload: dict[str, Any], progress: ProgressReporter, job_id: int
        ) -> dict[str, Any]:
            del payload, job_id
            job_repository.request_cancel(enqueued.id)
            progress.raise_if_cancelled()
            raise AssertionError("the checkpoint must have raised")

    _worker(job_repository, CheckpointingHandler()).run_once()

    assert job_repository.get(enqueued.id).status == "cancelled"


def test_the_cancel_signal_is_a_control_flow_exception_not_a_domain_error() -> None:
    """It never reaches the HTTP layer, so it carries no error code."""
    assert not hasattr(JobCancelledError(1), "error_code")
