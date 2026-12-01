"""Job worker entry point (S-6.18).

One process, `WORKER_CONCURRENCY` workers inside it. A single worker runs on
the main thread, because that is the only thread `signal.alarm` can be armed
on and the alarm is what bounds a tight numerical loop (A-5); asking for more
than one puts each additional worker on its own thread, where
`JobProgressReporter`'s deadline is the limit instead. That is the trade the
concurrency setting buys, and it is made here rather than inside `JobWorker`,
which should not know how its process was started.

The registry-consistency check of S-15.4 runs before the first claim: a stored
plugin key whose implementation has been removed would otherwise surface as a
failed job much later, and the worker is the process that would fail.
"""

from __future__ import annotations

import os
import signal
import threading
from types import FrameType

from app.config.database import get_session_factory
from app.config.logging_config import configure_logging, get_logger
from app.config.settings import Settings, get_settings
from app.config.tracing import configure_tracing
from app.constants.jobs import WORKER_ID_PREFIX
from app.constants.log_events import STARTUP_REGISTRY_CHECKED
from app.dependencies import build_dependencies
from app.repositories.job_repository import JobRepository
from app.services.job_handler_registry import JobHandlerRegistry
from app.services.job_worker import JobWorker

logger = get_logger(__name__)

FIRST_WORKER_ORDINAL = 1
SINGLE_WORKER = 1
STOP_SIGNALS = (signal.SIGINT, signal.SIGTERM)


def build_worker(
    settings: Settings,
    job_repository: JobRepository,
    handler_registry: JobHandlerRegistry,
    worker_id: str,
) -> JobWorker:
    """One worker, named so two in the same process cannot claim as the same
    identity: `jobs.worker_id` is what `release_stale` recovers against.

    It takes the two collaborators it uses rather than the whole container,
    so every limit below is visibly a setting and nothing else is in reach.
    """
    return JobWorker(
        job_repository=job_repository,
        handler_registry=handler_registry,
        job_types=settings.worker_job_types,
        poll_interval_seconds=settings.job_poll_interval_seconds,
        heartbeat_interval_seconds=settings.job_heartbeat_interval_seconds,
        heartbeat_timeout_seconds=settings.job_heartbeat_timeout_seconds,
        job_timeout_seconds=settings.job_timeout_seconds,
        max_job_attempts=settings.max_job_attempts,
        worker_id=worker_id,
    )


def worker_id_for(ordinal: int) -> str:
    """The process identifies itself by pid, not by host name: this is a
    single-machine tool and the pid is what an operator has to `kill`."""
    return f"{WORKER_ID_PREFIX}-{os.getpid()}-{ordinal}"


def run_worker(settings: Settings | None = None) -> None:
    resolved = settings or get_settings()
    configure_logging(resolved)
    configure_tracing(resolved)

    dependencies = build_dependencies(resolved, get_session_factory())
    dependencies.registry_consistency_checker.assert_consistent()
    logger.info(STARTUP_REGISTRY_CHECKED)

    workers = tuple(
        build_worker(
            resolved,
            dependencies.job_repository,
            dependencies.registries.job_handlers,
            worker_id_for(ordinal),
        )
        for ordinal in range(
            FIRST_WORKER_ORDINAL, FIRST_WORKER_ORDINAL + resolved.worker_concurrency
        )
    )
    _install_stop_handlers(workers)

    if len(workers) == SINGLE_WORKER:
        workers[0].run_forever()
        return
    threads = [
        threading.Thread(target=worker.run_forever, name=worker_id_for(ordinal), daemon=False)
        for ordinal, worker in enumerate(workers, start=FIRST_WORKER_ORDINAL)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()


def _install_stop_handlers(workers: tuple[JobWorker, ...]) -> None:
    """A stop is asked for, not forced: the worker finishes the job it holds
    and then leaves the loop, so a killed process never leaves a half-written
    run behind for `release_stale` to retry."""

    def stop(signal_number: int, frame: FrameType | None) -> None:
        del signal_number, frame
        for worker in workers:
            worker.stop()

    for stop_signal in STOP_SIGNALS:
        signal.signal(stop_signal, stop)


if __name__ == "__main__":
    run_worker()
