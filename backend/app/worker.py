"""Job worker entry point (S-6.18). Filled in by the job-queue task; this
module owns process start-up only."""

from __future__ import annotations

from app.config.logging_config import configure_logging, get_logger
from app.config.settings import get_settings
from app.config.tracing import configure_tracing

logger = get_logger(__name__)


def run() -> None:
    settings = get_settings()
    configure_logging(settings)
    configure_tracing(settings)
    raise NotImplementedError("JobWorker is wired in the job-queue task (S-6.18)")


if __name__ == "__main__":
    run()
