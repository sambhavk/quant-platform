"""The job endpoints (S-8.7).

Cancellation is the repository's decision, because only it can tell whether
the row is still cancellable without a race (AC-job-4).
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.constants.endpoints import JOB_BY_ID, JOB_CANCEL, JOBS
from app.models.api.job_response import JobResponse
from app.models.api.page import Page
from app.repositories.job_repository import JobRepository
from app.routers.pagination import (
    DEFAULT_LIMIT,
    DEFAULT_OFFSET,
    LimitQuery,
    OffsetQuery,
    paginate,
)
from app.routers.providers import get_job_repository

router = APIRouter(tags=["jobs"])

InjectedJobs = Annotated[JobRepository, Depends(get_job_repository)]
StatusQuery = Annotated[str | None, Query(min_length=1)]
JobTypeQuery = Annotated[str | None, Query(min_length=1)]


@router.get(JOBS, response_model=Page[JobResponse])
def list_jobs(
    jobs: InjectedJobs,
    limit: LimitQuery = DEFAULT_LIMIT,
    offset: OffsetQuery = DEFAULT_OFFSET,
    status: StatusQuery = None,
    job_type: JobTypeQuery = None,
) -> Page[JobResponse]:
    records = jobs.list_jobs(limit, offset, status, job_type)
    return paginate(
        [JobResponse.from_record(record) for record in records],
        jobs.count_jobs(status, job_type),
        limit,
        offset,
    )


@router.get(JOB_BY_ID, response_model=JobResponse)
def read_job(job_id: int, jobs: InjectedJobs) -> JobResponse:
    return JobResponse.from_record(jobs.get(job_id))


@router.post(JOB_CANCEL, response_model=JobResponse)
def cancel_job(job_id: int, jobs: InjectedJobs) -> JobResponse:
    jobs.request_cancel(job_id)
    return JobResponse.from_record(jobs.get(job_id))
