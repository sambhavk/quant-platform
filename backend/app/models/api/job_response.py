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
    attempt_count: int
    created_at: datetime
    error_code: str | None = None
    error_message: str | None = None
    result: dict[str, Any] | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None
    cancel_requested: bool = False

    @classmethod
    def from_record(cls, record: JobRecord) -> JobResponse:
        return cls(
            id=record.id,
            job_type=record.job_type,
            status=record.status,
            progress=record.progress,
            attempt_count=record.attempt_count,
            created_at=record.created_at,
            error_code=record.error_code,
            error_message=record.error_message,
            result=record.result,
            started_at=record.started_at,
            finished_at=record.finished_at,
            cancel_requested=record.cancel_requested,
        )
