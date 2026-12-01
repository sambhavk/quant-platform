"""The job endpoints (S-8.7).

Cancellation is the repository's decision, because only it can tell whether
the row is still cancellable without a race (AC-job-4).
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response

from app.constants.endpoints import (
    HTTP_STATUS_NO_CONTENT,
    JOB_BY_ID,
    JOB_CANCEL,
    JOB_RETRY,
    JOBS,
)
from app.constants.errors import ERR_VALIDATION
from app.constants.jobs import JOB_STATUS_FILTER_TERMINAL
from app.exceptions.domain_error import DomainError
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
from app.routers.providers import get_job_repository, get_job_subject_namer
from app.services.job_subject_namer import JobSubjectNamer

router = APIRouter(tags=["jobs"])

InjectedJobs = Annotated[JobRepository, Depends(get_job_repository)]
InjectedSubjects = Annotated[JobSubjectNamer, Depends(get_job_subject_namer)]
StatusQuery = Annotated[str | None, Query(min_length=1)]
JobTypeQuery = Annotated[str | None, Query(min_length=1)]


@router.get(JOBS, response_model=Page[JobResponse])
def list_jobs(
    jobs: InjectedJobs,
    subjects: InjectedSubjects,
    limit: LimitQuery = DEFAULT_LIMIT,
    offset: OffsetQuery = DEFAULT_OFFSET,
    status: StatusQuery = None,
    job_type: JobTypeQuery = None,
) -> Page[JobResponse]:
    """The subjects are named for the whole page at once, so the Jobs screen
    prints "Momentum tree, Reliance v8" without a request per row
    (S-25.2 G-6)."""
    records = jobs.list_jobs(limit, offset, status, job_type)
    named = subjects.name_all(records)
    return paginate(
        [JobResponse.from_record(record, named.get(record.id)) for record in records],
        jobs.count_jobs(status, job_type),
        limit,
        offset,
    )


@router.delete(JOBS, status_code=HTTP_STATUS_NO_CONTENT)
def clear_finished_jobs(jobs: InjectedJobs, status: StatusQuery = None) -> Response:
    """ "Clear finished" on the Jobs screen. The only status it accepts is
    `terminal`, because clearing a queued or running job would lose a job
    rather than a record of one."""
    if status != JOB_STATUS_FILTER_TERMINAL:
        raise DomainError(
            ERR_VALIDATION,
            details={"status": status, "allowed": [JOB_STATUS_FILTER_TERMINAL]},
        )
    jobs.delete_terminal()
    return Response(status_code=HTTP_STATUS_NO_CONTENT)


@router.get(JOB_BY_ID, response_model=JobResponse)
def read_job(job_id: int, jobs: InjectedJobs, subjects: InjectedSubjects) -> JobResponse:
    record = jobs.get(job_id)
    return JobResponse.from_record(record, subjects.name_all([record]).get(record.id))


@router.post(JOB_CANCEL, response_model=JobResponse)
def cancel_job(job_id: int, jobs: InjectedJobs) -> JobResponse:
    jobs.request_cancel(job_id)
    return JobResponse.from_record(jobs.get(job_id))


@router.post(JOB_RETRY, response_model=JobResponse)
def retry_job(job_id: int, jobs: InjectedJobs, subjects: InjectedSubjects) -> JobResponse:
    """A failed job goes back in the queue as the next attempt, keeping its
    payload: the Jobs screen's retry is for a job that failed on something
    transient, and re-submitting by hand would lose which row it was."""
    jobs.retry(job_id)
    record = jobs.get(job_id)
    return JobResponse.from_record(record, subjects.name_all([record]).get(record.id))
