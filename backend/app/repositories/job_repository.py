"""The job queue's persistence contract (S-6.18)."""

from __future__ import annotations

from abc import ABC, abstractmethod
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
    def claim_next(self, worker_id: str, job_types: tuple[str, ...]) -> JobRecord | None: ...

    @abstractmethod
    def update_progress(self, job_id: int, progress: float) -> None: ...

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
