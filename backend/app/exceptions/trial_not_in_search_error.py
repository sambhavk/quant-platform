"""A trial that does not belong to the named search run."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_TRIAL_NOT_IN_SEARCH
from app.exceptions.domain_error import DomainError


class TrialNotInSearchError(DomainError):
    code: ClassVar[str] = ERR_TRIAL_NOT_IN_SEARCH
