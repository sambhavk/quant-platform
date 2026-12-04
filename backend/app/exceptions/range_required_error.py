"""A run that needs a date range and was given none.

Separate from RangeNotApplicableError rather than one "bad range" code: the
two tell the caller opposite things, and the Build screen shows the From/To
pair for one and hides it for the other.
"""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_RANGE_REQUIRED
from app.exceptions.domain_error import DomainError


class RangeRequiredError(DomainError):
    code: ClassVar[str] = ERR_RANGE_REQUIRED
