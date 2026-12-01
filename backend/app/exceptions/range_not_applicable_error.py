"""A date range given for a run whose dates come from its named periods."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_RANGE_NOT_APPLICABLE
from app.exceptions.domain_error import DomainError


class RangeNotApplicableError(DomainError):
    code: ClassVar[str] = ERR_RANGE_NOT_APPLICABLE
