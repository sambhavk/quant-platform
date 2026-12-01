"""The worker loop (S-6.18).

One job at a time, claimed with FOR UPDATE SKIP LOCKED, with a heartbeat
written from a background thread so a long numerical loop still proves it is
alive without having to call back into the queue itself.

The time limit is enforced twice, because neither mechanism alone covers both
cases. A SIGALRM interrupts even a tight numerical loop, which is what
JOB_TIMEOUT_SECONDS is for (A-5), but signals can only be installed on the
main thread - and AC-job-5 runs two workers as threads. So the alarm is armed
when the worker is on the main thread, which is how the worker process runs,
and the deadline is additionally enforced at every progress and cancel
checkpoint by JobProgressReporter, which works in any thread. A thread pool
was rejected outright: a future that times out leaves its work running, so it
would bound the reported duration without bounding the compute.
"""

from __future__ import annotations

import signal
import threading
import traceback
from types import FrameType
from typing import Any

from app.config.logging_config import get_logger
from app.constants.errors import ERR_INTERNAL
from app.constants.log_events import (
    JOB_CANCELLED,
    JOB_CLAIMED,
    JOB_FAILED,
    JOB_RELEASED_STALE,
    JOB_SUCCEEDED,
)
from app.exceptions.domain_error import DomainError
from app.exceptions.job_cancelled_error import JobCancelledError
from app.exceptions.job_timeout_error import JobTimeoutError
from app.models.api.job_record import JobRecord
from app.repositories.job_repository import JobRepository
from app.services.job_handler_registry import JobHandlerRegistry
from app.services.job_progress_reporter import JobProgressReporter

logger = get_logger(__name__)

TIMEOUT_MESSAGE = "job exceeded the configured job timeout"
NO_ALARM = 0


class JobWorker:
    def __init__(
        self,
        job_repository: JobRepository,
        handler_registry: JobHandlerRegistry,
        job_types: tuple[str, ...],
        poll_interval_seconds: float,
        heartbeat_interval_seconds: float,
        heartbeat_timeout_seconds: int,
        job_timeout_seconds: int,
        max_job_attempts: int,
        worker_id: str,
    ) -> None:
        self._job_repository = job_repository
        self._handler_registry = handler_registry
        self._job_types = job_types
        self._poll_interval_seconds = poll_interval_seconds
        self._heartbeat_interval_seconds = heartbeat_interval_seconds
        self._heartbeat_timeout_seconds = heartbeat_timeout_seconds
        self._job_timeout_seconds = job_timeout_seconds
        self._max_job_attempts = max_job_attempts
        self._worker_id = worker_id
        self._stopping = threading.Event()

    def run_forever(self) -> None:
        while not self._stopping.is_set():
            released = self._job_repository.release_stale(
                self._heartbeat_timeout_seconds, self._max_job_attempts
            )
            if released:
                logger.bind(released=released, worker_id=self._worker_id).info(JOB_RELEASED_STALE)
            if not self.run_once():
                self._stopping.wait(self._poll_interval_seconds)

    def stop(self) -> None:
        self._stopping.set()

    def run_once(self) -> bool:
        """Returns whether a job was claimed, so the caller knows whether to
        sleep before looking again."""
        claimed = self._job_repository.claim_next(self._worker_id, self._job_types)
        if claimed is None:
            return False
        logger.bind(job_id=claimed.id, job_type=claimed.job_type).info(JOB_CLAIMED)
        self._execute_claimed(claimed)
        return True

    def _execute_claimed(self, job: JobRecord) -> None:
        heartbeat = self._start_heartbeat(job.id)
        try:
            result = self._run_handler(job)
        except JobCancelledError:
            self._job_repository.mark_cancelled(job.id)
            logger.bind(job_id=job.id).info(JOB_CANCELLED)
        except DomainError as failure:
            self._job_repository.mark_failed(job.id, failure.error_code, failure.message)
            logger.bind(job_id=job.id, error_code=failure.error_code).error(JOB_FAILED)
        except JobTimeoutError:
            self._job_repository.mark_failed(job.id, ERR_INTERNAL, TIMEOUT_MESSAGE)
            logger.bind(job_id=job.id, timeout_seconds=self._job_timeout_seconds).error(JOB_FAILED)
        except Exception:
            self._job_repository.mark_failed(job.id, ERR_INTERNAL, traceback.format_exc())
            logger.bind(job_id=job.id).error(JOB_FAILED, exc_info=True)
        else:
            self._job_repository.mark_succeeded(job.id, result)
            logger.bind(job_id=job.id, job_type=job.job_type).info(JOB_SUCCEEDED)
        finally:
            heartbeat.set()

    def _run_handler(self, job: JobRecord) -> dict[str, Any]:
        handler = self._handler_registry.get(job.job_type)
        handler.payload_model.model_validate(job.payload)
        progress = JobProgressReporter(
            job_repository=self._job_repository,
            job_id=job.id,
            throttle_seconds=self._heartbeat_interval_seconds,
            timeout_seconds=self._job_timeout_seconds,
        )
        with _AlarmTimeout(self._job_timeout_seconds, job.id):
            return handler.execute(job.payload, progress, job.id)

    def _start_heartbeat(self, job_id: int) -> threading.Event:
        done = threading.Event()

        def beat() -> None:
            while not done.wait(self._heartbeat_interval_seconds):
                self._job_repository.write_heartbeat(job_id)

        threading.Thread(target=beat, name=f"heartbeat-{job_id}", daemon=True).start()
        return done


class _AlarmTimeout:
    """A context manager so the alarm is always cancelled, including on the
    error paths. Off the main thread it does nothing and the reporter's
    deadline is the only limit."""

    def __init__(self, seconds: int, job_id: int) -> None:
        self._seconds = seconds
        self._job_id = job_id
        self._is_armable = threading.current_thread() is threading.main_thread()
        self._previous: Any = None

    def __enter__(self) -> None:
        if not self._is_armable:
            return
        self._previous = signal.signal(signal.SIGALRM, self._raise_timeout)
        signal.alarm(self._seconds)

    def __exit__(self, *_: object) -> None:
        if not self._is_armable:
            return
        signal.alarm(NO_ALARM)
        if self._previous is not None:
            signal.signal(signal.SIGALRM, self._previous)

    def _raise_timeout(self, signal_number: int, frame: FrameType | None) -> None:
        del signal_number, frame
        raise JobTimeoutError(self._job_id, self._seconds)
