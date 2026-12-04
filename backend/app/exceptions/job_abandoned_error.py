"""A job whose attempts ran out after a worker stopped reporting."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_JOB_ABANDONED
from app.exceptions.domain_error import DomainError


class JobAbandonedError(DomainError):
    code: ClassVar[str] = ERR_JOB_ABANDONED
