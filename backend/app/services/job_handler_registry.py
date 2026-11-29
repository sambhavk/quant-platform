"""JobHandlerRegistry (S-24.17). Its key space is the legal job-type set:
jobs.job_type carries no CHECK, so a new job type is one handler file and one
registration line with no migration."""

from __future__ import annotations

from app.exceptions.unknown_job_type_error import UnknownJobTypeError
from app.services.job_handler import JobHandler


class JobHandlerRegistry:
    def __init__(self) -> None:
        self._handlers: dict[str, JobHandler] = {}

    def register(self, handler: JobHandler) -> None:
        self._handlers[handler.job_type] = handler

    def get(self, job_type: str) -> JobHandler:
        try:
            return self._handlers[job_type]
        except KeyError:
            raise UnknownJobTypeError(details={"job_type": job_type}) from None

    def all(self) -> tuple[JobHandler, ...]:
        return tuple(self._handlers.values())

    def keys(self) -> tuple[str, ...]:
        return tuple(self._handlers)
