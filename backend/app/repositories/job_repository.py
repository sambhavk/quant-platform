"""The job queue's persistence contract (S-6.18)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Sequence
from typing import Any

from app.models.api.job_record import JobRecord


class JobRepository(ABC):
    @abstractmethod
    def enqueue(
        self, job_type: str, payload: dict[str, Any], idempotency_key: str | None
    ) -> JobRecord:
        """Returns the existing queued or running row when the idempotency key
        matches one, rather than inserting a second."""

    @abstractmethod
    def get(self, job_id: int) -> JobRecord: ...

    @abstractmethod
    def list_jobs(
        self,
        limit: int,
        offset: int,
        status: str | None = None,
        job_type: str | None = None,
    ) -> tuple[JobRecord, ...]:
        """Newest first."""

    @abstractmethod
    def count_jobs(self, status: str | None = None, job_type: str | None = None) -> int: ...

    @abstractmethod
    def list_unfinished_subject_ids(self, job_type: str, subject_ids: Sequence[int]) -> set[int]:
        """Which of those strategy version ids a queued or running job of that
        type names in its payload.

        The jobs table answers it rather than the strategies table reading
        payloads it does not own (S-25.2 G-3): "is a search in flight" is a
        fact about jobs. The payload field is `strategy_version_id`, which
        every version-scoped job type carries."""

    @abstractmethod
    def count_unfinished(self, job_type: str) -> int:
        """How many jobs of that type are queued or running. Read by anything
        that must not act while a job type could still be writing - the
        artifact store's orphan deletion, for one (S-25.2 G-6)."""

    @abstractmethod
    def retry(self, job_id: int) -> None:
        """Puts a failed job back in the queue as a fresh attempt, clearing
        the error it failed with. Raises JobNotRetryableError for a job in any
        other status: a queued one is already waiting, a running one is still
        going, and a succeeded one has nothing to retry (S-25.2 G-6).

        Raises JobAlreadyLiveError when another job of the same type is live
        under the same idempotency key: the queue's unique index covers queued
        and running rows, so requeueing this one would violate it."""

    @abstractmethod
    def delete_terminal(self) -> int:
        """Removes every job that has reached a terminal status and answers
        how many went. The Jobs screen's "Clear finished"; a queued or running
        row is never touched."""

    @abstractmethod
    def claim_next(self, worker_id: str, job_types: tuple[str, ...]) -> JobRecord | None: ...

    @abstractmethod
    def update_progress(
        self, job_id: int, progress: float, detail: dict[str, Any] | None = None
    ) -> None:
        """Records how far along the job is, and optionally the counters
        behind that fraction. Omitting the detail leaves the stored one as it
        was (S-25.2 G-5)."""

    @abstractmethod
    def write_heartbeat(self, job_id: int) -> None: ...

    @abstractmethod
    def mark_succeeded(self, job_id: int, result: dict[str, Any]) -> None: ...

    @abstractmethod
    def mark_failed(self, job_id: int, error_code: str, error_message: str) -> None: ...

    @abstractmethod
    def mark_cancelled(self, job_id: int) -> None: ...

    @abstractmethod
    def request_cancel(self, job_id: int) -> None: ...

    @abstractmethod
    def is_cancel_requested(self, job_id: int) -> bool: ...

    @abstractmethod
    def release_stale(self, heartbeat_timeout_seconds: int, max_attempts: int) -> int:
        """Returns silent running jobs to the queue, and fails them once their
        attempts are exhausted."""
