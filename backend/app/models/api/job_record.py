"""One row of the job queue as the rest of the platform sees it (S-6.18)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from app.constants.jobs import TERMINAL_JOB_STATUSES


@dataclass(frozen=True, slots=True)
class JobRecord:
    id: int
    job_type: str
    status: str
    payload: dict[str, Any]
    progress: float
    attempt_count: int
    created_at: datetime
    idempotency_key: str | None = None
    worker_id: str | None = None
    result: dict[str, Any] | None = None
    error_code: str | None = None
    error_message: str | None = None
    cancel_requested: bool = False
    heartbeat_at: datetime | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None
    # The counters the job type reported alongside its fraction, or None when
    # it reported none. Replaces an `extra` field that nothing ever wrote,
    # because nothing persisted it (S-25.2 G-5).
    progress_detail: dict[str, Any] | None = None

    @property
    def is_terminal(self) -> bool:
        return self.status in TERMINAL_JOB_STATUSES
