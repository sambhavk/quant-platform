"""A cancel request against a job that has already finished."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_JOB_NOT_CANCELLABLE
from app.exceptions.domain_error import DomainError


class JobNotCancellableError(DomainError):
    code: ClassVar[str] = ERR_JOB_NOT_CANCELLABLE
