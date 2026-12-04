"""A job identifier resolves to no row."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_JOB_NOT_FOUND
from app.exceptions.domain_error import DomainError


class JobNotFoundError(DomainError):
    code: ClassVar[str] = ERR_JOB_NOT_FOUND
