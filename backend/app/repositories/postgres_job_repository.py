"""The job queue in Postgres (S-6.18).

A claim is one UPDATE over a FOR UPDATE SKIP LOCKED subquery, which is what
lets several workers share one queue with no broker and no Redis: a row being
claimed is skipped rather than waited on, so two workers never run the same
job.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import BigInteger, CursorResult, Select, delete, desc, func, select, text, update
from sqlalchemy.orm import Session, sessionmaker

from app.constants.errors import ERR_JOB_ABANDONED, ERROR_MESSAGES
from app.constants.jobs import (
    JOB_STATUS_CANCELLED,
    JOB_STATUS_FAILED,
    JOB_STATUS_QUEUED,
    JOB_STATUS_RUNNING,
    JOB_STATUS_SUCCEEDED,
    PAYLOAD_FIELD_STRATEGY_VERSION_ID,
    TERMINAL_JOB_STATUSES,
    UNFINISHED_JOB_STATUSES,
)
from app.exceptions.job_already_live_error import JobAlreadyLiveError
from app.exceptions.job_not_cancellable_error import JobNotCancellableError
from app.exceptions.job_not_found_error import JobNotFoundError
from app.exceptions.job_not_retryable_error import JobNotRetryableError
from app.models.api.job_record import JobRecord
from app.models.orm.job import Job
from app.repositories.job_repository import JobRepository

CLAIM_STATEMENT = text(
    """
    UPDATE jobs SET
        status = :running,
        worker_id = :worker_id,
        started_at = now(),
        heartbeat_at = now(),
        attempt_count = attempt_count + 1,
        updated_at = now()
    WHERE id = (
        SELECT id FROM jobs
        WHERE status = :queued AND job_type = ANY(:job_types)
        ORDER BY created_at
        FOR UPDATE SKIP LOCKED
        LIMIT 1
    )
    RETURNING id
    """
)
NO_PROGRESS = 0.0
# What a retried job's attempt count goes back to, because a person asking for
# one more attempt starts the counting again.
FIRST_ATTEMPT = 0
FULL_PROGRESS = 1.0


class PostgresJobRepository(JobRepository):
    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def enqueue(
        self, job_type: str, payload: dict[str, Any], idempotency_key: str | None
    ) -> JobRecord:
        with self._session_factory() as session:
            if idempotency_key is not None:
                existing = self._find_live_by_key(session, job_type, idempotency_key)
                if existing is not None:
                    return self._to_record(existing)
            row = Job(
                job_type=job_type,
                status=JOB_STATUS_QUEUED,
                payload=payload,
                progress=NO_PROGRESS,
                idempotency_key=idempotency_key,
            )
            session.add(row)
            session.commit()
            session.refresh(row)
            return self._to_record(row)

    def get(self, job_id: int) -> JobRecord:
        with self._session_factory() as session:
            return self._to_record(self._require(session, job_id))

    def list_jobs(
        self,
        limit: int,
        offset: int,
        status: str | None = None,
        job_type: str | None = None,
    ) -> tuple[JobRecord, ...]:
        statement = (
            self._filtered(select(Job), status, job_type)
            .order_by(desc(Job.created_at), desc(Job.id))
            .limit(limit)
            .offset(offset)
        )
        with self._session_factory() as session:
            rows = session.execute(statement).scalars().all()
        return tuple(self._to_record(row) for row in rows)

    def count_jobs(self, status: str | None = None, job_type: str | None = None) -> int:
        statement = self._filtered(select(func.count()).select_from(Job), status, job_type)
        with self._session_factory() as session:
            return int(session.execute(statement).scalar_one())

    @staticmethod
    def _filtered(
        statement: Select[*tuple[Any, ...]], status: str | None, job_type: str | None
    ) -> Select[*tuple[Any, ...]]:
        if status is not None:
            statement = statement.where(Job.status == status)
        if job_type is not None:
            statement = statement.where(Job.job_type == job_type)
        return statement

    def list_unfinished_subject_ids(self, job_type: str, subject_ids: Sequence[int]) -> set[int]:
        if not subject_ids:
            return set()
        statement = select(
            Job.payload[PAYLOAD_FIELD_STRATEGY_VERSION_ID].astext.cast(BigInteger)
        ).where(
            Job.job_type == job_type,
            Job.status.in_(UNFINISHED_JOB_STATUSES),
            Job.payload[PAYLOAD_FIELD_STRATEGY_VERSION_ID].astext.cast(BigInteger).in_(subject_ids),
        )
        with self._session_factory() as session:
            return {int(row[0]) for row in session.execute(statement).all()}

    def count_unfinished(self, job_type: str) -> int:
        statement = (
            select(func.count())
            .select_from(Job)
            .where(Job.job_type == job_type, Job.status.in_(UNFINISHED_JOB_STATUSES))
        )
        with self._session_factory() as session:
            return int(session.execute(statement).scalar_one())

    def retry(self, job_id: int) -> None:
        with self._session_factory() as session:
            row = self._require(session, job_id)
            if row.status != JOB_STATUS_FAILED:
                raise JobNotRetryableError(details={"job_id": job_id, "status": row.status})
            self._assert_key_is_free(session, row)
            row.status = JOB_STATUS_QUEUED
            row.error_code = None
            row.error_message = None
            row.worker_id = None
            row.started_at = None
            row.finished_at = None
            row.heartbeat_at = None
            row.progress = NO_PROGRESS
            # Cleared, not kept: a job that was cancelled and then failed must
            # not be cancelled again the moment it is claimed, and last
            # attempt's counters beside a fresh queue position would read as
            # this attempt's progress.
            row.cancel_requested = False
            row.progress_detail = None
            # Reset, because the stale-release cap exists to stop a job that
            # keeps crashing from cycling on its own. A person asking for one
            # more attempt is not that, and a retried job at the cap would be
            # abandoned on its first missed heartbeat.
            row.attempt_count = FIRST_ATTEMPT
            session.commit()

    @staticmethod
    def _assert_key_is_free(session: Session, row: Job) -> None:
        """The unique index covers queued and running rows only, so a failed
        job's key may have been reused by a live one. Requeueing this row
        would then violate it at commit, which is a 500 for what is really a
        conflict."""
        if row.idempotency_key is None:
            return
        live = (
            session.execute(
                select(Job.id).where(
                    Job.job_type == row.job_type,
                    Job.idempotency_key == row.idempotency_key,
                    Job.status.in_(UNFINISHED_JOB_STATUSES),
                )
            )
            .scalars()
            .all()
        )
        if any(candidate != row.id for candidate in live):
            raise JobAlreadyLiveError(
                details={"job_id": row.id, "idempotency_key": row.idempotency_key}
            )

    def delete_terminal(self) -> int:
        with self._session_factory() as session:
            deleted: CursorResult[Any] = session.execute(  # type: ignore[assignment]
                delete(Job).where(Job.status.in_(TERMINAL_JOB_STATUSES))
            )
            session.commit()
            return int(deleted.rowcount)

    def claim_next(self, worker_id: str, job_types: tuple[str, ...]) -> JobRecord | None:
        if not job_types:
            return None
        with self._session_factory() as session:
            claimed_id = session.execute(
                CLAIM_STATEMENT,
                {
                    "running": JOB_STATUS_RUNNING,
                    "queued": JOB_STATUS_QUEUED,
                    "worker_id": worker_id,
                    "job_types": list(job_types),
                },
            ).scalar_one_or_none()
            session.commit()
            if claimed_id is None:
                return None
            return self._to_record(self._require(session, int(claimed_id)))

    def update_progress(
        self, job_id: int, progress: float, detail: dict[str, Any] | None = None
    ) -> None:
        """The detail travels with the fraction, because they describe the same
        moment: writing them separately would let the screen read "trial 11 of
        15" beside a fraction from a different trial (S-25.2 G-5). Omitted,
        the stored detail is left as it was rather than cleared."""
        bounded = min(max(progress, NO_PROGRESS), FULL_PROGRESS)
        fields: dict[str, Any] = {"progress": bounded, "heartbeat_at": datetime.now(UTC)}
        if detail is not None:
            fields["progress_detail"] = detail
        self._apply(job_id, **fields)

    def write_heartbeat(self, job_id: int) -> None:
        self._apply(job_id, heartbeat_at=datetime.now(UTC))

    def mark_succeeded(self, job_id: int, result: dict[str, Any]) -> None:
        self._apply(
            job_id,
            status=JOB_STATUS_SUCCEEDED,
            result=result,
            progress=FULL_PROGRESS,
            finished_at=datetime.now(UTC),
        )

    def mark_failed(self, job_id: int, error_code: str, error_message: str) -> None:
        self._apply(
            job_id,
            status=JOB_STATUS_FAILED,
            error_code=error_code,
            error_message=error_message,
            finished_at=datetime.now(UTC),
        )

    def mark_cancelled(self, job_id: int) -> None:
        self._apply(job_id, status=JOB_STATUS_CANCELLED, finished_at=datetime.now(UTC))

    def request_cancel(self, job_id: int) -> None:
        """A terminal job cannot be cancelled: saying so is more useful than
        silently setting a flag nothing will read."""
        with self._session_factory() as session:
            row = self._require(session, job_id)
            if row.status in TERMINAL_JOB_STATUSES:
                raise JobNotCancellableError(details={"job_id": job_id, "status": row.status})
            row.cancel_requested = True
            session.commit()

    def is_cancel_requested(self, job_id: int) -> bool:
        with self._session_factory() as session:
            statement = select(Job.cancel_requested).where(Job.id == job_id)
            requested = session.scalars(statement).one_or_none()
            if requested is None:
                raise JobNotFoundError(details={"job_id": job_id})
            return bool(requested)

    def release_stale(self, heartbeat_timeout_seconds: int, max_attempts: int) -> int:
        """A worker that died mid-job leaves a running row nobody is working
        on. Returning it to the queue is recovery; doing so for ever is a
        loop, so an exhausted row is failed with ERR_JOB_ABANDONED."""
        cutoff = datetime.now(UTC) - timedelta(seconds=heartbeat_timeout_seconds)
        with self._session_factory() as session:
            stale = list(
                session.scalars(
                    select(Job).where(
                        Job.status == JOB_STATUS_RUNNING,
                        Job.heartbeat_at.is_not(None),
                        Job.heartbeat_at < cutoff,
                    )
                ).all()
            )
            for row in stale:
                if row.attempt_count >= max_attempts:
                    row.status = JOB_STATUS_FAILED
                    row.error_code = ERR_JOB_ABANDONED
                    row.error_message = ERROR_MESSAGES[ERR_JOB_ABANDONED]
                    row.finished_at = datetime.now(UTC)
                else:
                    row.status = JOB_STATUS_QUEUED
                    row.worker_id = None
                    row.heartbeat_at = None
                    row.started_at = None
            session.commit()
            return len(stale)

    def _apply(self, job_id: int, **columns: Any) -> None:
        with self._session_factory() as session:
            statement = update(Job).where(Job.id == job_id).values(**columns)
            result: CursorResult[Any] = session.execute(statement)  # type: ignore[assignment]
            session.commit()
            if result.rowcount == 0:
                raise JobNotFoundError(details={"job_id": job_id})

    @staticmethod
    def _find_live_by_key(session: Session, job_type: str, idempotency_key: str) -> Job | None:
        statement = select(Job).where(
            Job.job_type == job_type,
            Job.idempotency_key == idempotency_key,
            Job.status.in_((JOB_STATUS_QUEUED, JOB_STATUS_RUNNING)),
        )
        return session.scalars(statement).one_or_none()

    @staticmethod
    def _require(session: Session, job_id: int) -> Job:
        row = session.get(Job, job_id)
        if row is None:
            raise JobNotFoundError(details={"job_id": job_id})
        return row

    @staticmethod
    def _to_record(row: Job) -> JobRecord:
        return JobRecord(
            id=row.id,
            job_type=row.job_type,
            status=row.status,
            payload=row.payload,
            progress=row.progress,
            progress_detail=row.progress_detail,
            attempt_count=row.attempt_count,
            created_at=row.created_at,
            idempotency_key=row.idempotency_key,
            worker_id=row.worker_id,
            result=row.result,
            error_code=row.error_code,
            error_message=row.error_message,
            cancel_requested=row.cancel_requested,
            heartbeat_at=row.heartbeat_at,
            started_at=row.started_at,
            finished_at=row.finished_at,
        )
