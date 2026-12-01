"""One job as the API returns it (S-8.7)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict

from app.models.api.job_record import JobRecord


class JobResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: int
    job_type: str
    status: str
    progress: float
    progress_detail: dict[str, Any] | None = None
    subject: str | None = None
    heartbeat_at: datetime | None = None
    attempt_count: int
    created_at: datetime
    error_code: str | None = None
    error_message: str | None = None
    result: dict[str, Any] | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None
    cancel_requested: bool = False

    @classmethod
    def from_record(cls, record: JobRecord, subject: str | None = None) -> JobResponse:
        """`subject` is what the job is about in words, which only a caller
        holding the whole page can work out without a query per row
        (S-25.2 G-6)."""
        return cls(
            id=record.id,
            job_type=record.job_type,
            status=record.status,
            progress=record.progress,
            progress_detail=record.progress_detail,
            subject=subject,
            heartbeat_at=record.heartbeat_at,
            attempt_count=record.attempt_count,
            created_at=record.created_at,
            error_code=record.error_code,
            error_message=record.error_message,
            result=record.result,
            started_at=record.started_at,
            finished_at=record.finished_at,
            cancel_requested=record.cancel_requested,
        )
