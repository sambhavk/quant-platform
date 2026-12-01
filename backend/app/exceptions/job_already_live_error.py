"""A retry blocked by a live job carrying the same idempotency key."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_JOB_ALREADY_LIVE
from app.exceptions.domain_error import DomainError


class JobAlreadyLiveError(DomainError):
    code: ClassVar[str] = ERR_JOB_ALREADY_LIVE
