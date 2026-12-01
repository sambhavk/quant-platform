"""What the worker process builds its workers from (S-6.18).

Every limit a worker enforces is a setting, and a worker that read a literal
instead would be silently unconfigurable: `WORKER_JOB_TYPES` is the one that
matters most, because a worker claiming a type it was told to leave alone is
how a dedicated worker stops being dedicated. So the test is behavioural - it
watches the claim the built worker makes - rather than a read of its fields.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any

import pytest

from app.config.settings import Settings
from app.constants.jobs import JOB_TYPE_BACKTEST, JOB_TYPE_MODEL_FIT
from app.models.api.job_record import JobRecord
from app.repositories.job_repository import JobRepository
from app.services.job_handler_registry import JobHandlerRegistry
from app.services.job_worker import JobWorker
from app.worker import build_worker, worker_id_for

WORKER_ID = "test-worker"
FIRST_ORDINAL = 1
HEARTBEAT_TIMEOUT_SECONDS = 17
MAX_ATTEMPTS = 2


class RecordingJobRepository(JobRepository):
    """Records the claim it was asked for and offers nothing, so `run_once`
    returns without executing a handler."""

    def __init__(self) -> None:
        self.claims: list[tuple[str, tuple[str, ...]]] = []
        self.stale_requests: list[tuple[int, int]] = []
        self.on_release: Callable[[], None] = lambda: None

    def claim_next(self, worker_id: str, job_types: tuple[str, ...]) -> JobRecord | None:
        self.claims.append((worker_id, job_types))
        return None

    def release_stale(self, heartbeat_timeout_seconds: int, max_attempts: int) -> int:
        self.stale_requests.append((heartbeat_timeout_seconds, max_attempts))
        self.on_release()
        return 0

    def enqueue(
        self, job_type: str, payload: dict[str, Any], idempotency_key: str | None
    ) -> JobRecord:
        raise NotImplementedError

    def update_progress(
        self, job_id: int, progress: float, detail: dict[str, Any] | None = None
    ) -> None:
        raise NotImplementedError

    def write_heartbeat(self, job_id: int) -> None:
        raise NotImplementedError

    def mark_succeeded(self, job_id: int, result: dict[str, Any]) -> None:
        raise NotImplementedError

    def mark_failed(self, job_id: int, error_code: str, error_message: str) -> None:
        raise NotImplementedError

    def mark_cancelled(self, job_id: int) -> None:
        raise NotImplementedError

    def request_cancel(self, job_id: int) -> None:
        raise NotImplementedError

    def is_cancel_requested(self, job_id: int) -> bool:
        raise NotImplementedError

    def get(self, job_id: int) -> JobRecord:
        raise NotImplementedError

    def list_jobs(
        self,
        limit: int,
        offset: int,
        status: str | None = None,
        job_type: str | None = None,
    ) -> tuple[JobRecord, ...]:
        raise NotImplementedError

    def count_jobs(self, status: str | None = None, job_type: str | None = None) -> int:
        raise NotImplementedError

    def list_unfinished_subject_ids(self, job_type: str, subject_ids: Sequence[int]) -> set[int]:
        raise NotImplementedError

    def count_unfinished(self, job_type: str) -> int:
        raise NotImplementedError

    def retry(self, job_id: int) -> None:
        raise NotImplementedError

    def delete_terminal(self) -> int:
        raise NotImplementedError


@pytest.fixture
def job_repository() -> RecordingJobRepository:
    return RecordingJobRepository()


def _worker(settings: Settings, job_repository: JobRepository) -> JobWorker:
    return build_worker(settings, job_repository, JobHandlerRegistry(), WORKER_ID)


def test_a_built_worker_claims_only_the_job_types_it_was_configured_with(
    job_repository: RecordingJobRepository,
) -> None:
    settings = Settings(worker_job_types=(JOB_TYPE_BACKTEST, JOB_TYPE_MODEL_FIT))
    worker = _worker(settings, job_repository)

    assert worker.run_once() is False
    assert job_repository.claims == [(WORKER_ID, (JOB_TYPE_BACKTEST, JOB_TYPE_MODEL_FIT))]


def test_the_stale_release_uses_the_configured_timeout_and_attempt_cap(
    job_repository: RecordingJobRepository,
) -> None:
    """`release_stale` is what recovers a killed worker, and it is bounded by
    two settings: a literal in either place would quietly change how long a
    dead job is held and how often it is retried.

    The loop is stopped from inside the first release rather than beforehand,
    because a worker asked to stop before it starts must not claim anything at
    all - which is the behaviour the other case relies on.
    """
    settings = Settings(
        job_heartbeat_timeout_seconds=HEARTBEAT_TIMEOUT_SECONDS,
        max_job_attempts=MAX_ATTEMPTS,
    )
    worker = _worker(settings, job_repository)
    job_repository.on_release = worker.stop

    worker.run_forever()

    assert job_repository.stale_requests == [(HEARTBEAT_TIMEOUT_SECONDS, MAX_ATTEMPTS)]


def test_two_workers_in_one_process_do_not_share_an_identity() -> None:
    """`jobs.worker_id` is what a claim is recorded under, so two workers in
    the same process must not be able to claim as the same one."""
    assert worker_id_for(FIRST_ORDINAL) != worker_id_for(FIRST_ORDINAL + 1)
