"""An ML version or a search with no validation period."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_VALIDATION_PERIOD_REQUIRED
from app.exceptions.domain_error import DomainError


class ValidationPeriodRequiredError(DomainError):
    code: ClassVar[str] = ERR_VALIDATION_PERIOD_REQUIRED
