"""The job-backed ProgressReporter (S-6.18).

It owns three things a long-running service needs and should not implement
itself: throttled progress writes, the cancel checkpoint, and the deadline.
The deadline lives here because every checkpoint is already a call into this
object, so the time limit is enforced wherever a service can be interrupted
safely - including in a worker that is not running on the main thread, where a
signal-based limit cannot reach (S-6.18).
"""

from __future__ import annotations

import time
from typing import Any

from app.exceptions.job_cancelled_error import JobCancelledError
from app.exceptions.job_timeout_error import JobTimeoutError
from app.repositories.job_repository import JobRepository

ALWAYS_REPORT_AT = 1.0
NO_DEADLINE = None


class JobProgressReporter:
    def __init__(
        self,
        job_repository: JobRepository,
        job_id: int,
        throttle_seconds: float,
        timeout_seconds: float | None = NO_DEADLINE,
    ) -> None:
        self._job_repository = job_repository
        self._job_id = job_id
        self._throttle_seconds = throttle_seconds
        self._timeout_seconds = timeout_seconds
        self._started_at = time.monotonic()
        self._last_written_at = 0.0

    def report(self, fraction: float, detail: dict[str, Any] | None = None) -> None:
        self._raise_if_over_deadline()
        now = time.monotonic()
        is_due = now - self._last_written_at >= self._throttle_seconds
        if not is_due and fraction < ALWAYS_REPORT_AT:
            return
        self._last_written_at = now
        self._job_repository.update_progress(self._job_id, fraction, detail)

    def raise_if_cancelled(self) -> None:
        self._raise_if_over_deadline()
        if self._job_repository.is_cancel_requested(self._job_id):
            raise JobCancelledError(self._job_id)

    def _raise_if_over_deadline(self) -> None:
        if self._timeout_seconds is None:
            return
        if time.monotonic() - self._started_at > self._timeout_seconds:
            raise JobTimeoutError(self._job_id, self._timeout_seconds)
