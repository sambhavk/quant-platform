"""No impact model is registered under the requested key."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_UNKNOWN_IMPACT_MODEL
from app.exceptions.domain_error import DomainError


class UnknownImpactModelError(DomainError):
    code: ClassVar[str] = ERR_UNKNOWN_IMPACT_MODEL
