"""Enqueue-and-answer, in one place (S-8.1).

Four endpoints accept work and answer 202 with the job to poll. The repeated
idempotency key is the job repository's rule - a key that matches a queued or
running row returns that row - so no router reimplements it.
"""

from __future__ import annotations

from pydantic import BaseModel

from app.constants.jobs import PAYLOAD_DUMP_MODE
from app.models.api.job_accepted_response import JobAcceptedResponse
from app.repositories.job_repository import JobRepository


def accepted(
    jobs: JobRepository,
    job_type: str,
    payload: BaseModel,
    idempotency_key: str | None,
) -> JobAcceptedResponse:
    record = jobs.enqueue(job_type, payload.model_dump(mode=PAYLOAD_DUMP_MODE), idempotency_key)
    return JobAcceptedResponse(job_id=record.id, job_type=record.job_type, status=record.status)
