"""A retry asked of a job that has not failed."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_JOB_NOT_RETRYABLE
from app.exceptions.domain_error import DomainError


class JobNotRetryableError(DomainError):
    code: ClassVar[str] = ERR_JOB_NOT_RETRYABLE
