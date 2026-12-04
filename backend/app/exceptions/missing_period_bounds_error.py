"""A period asked for its dates when it holds none.

An invariant rather than a user error: the callers that ask have already
established the period is present, so this fires only when that reasoning is
wrong. It carries ERR_PERIOD_NOT_APPLICABLE because that is what it would mean
to a caller - the version cannot supply that window.
"""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_PERIOD_NOT_APPLICABLE
from app.exceptions.domain_error import DomainError


class MissingPeriodBoundsError(DomainError):
    code: ClassVar[str] = ERR_PERIOD_NOT_APPLICABLE
