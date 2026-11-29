"""A learner family needs a discretization configuration."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_DISCRETIZER_REQUIRED
from app.exceptions.domain_error import DomainError


class DiscretizerRequiredError(DomainError):
    code: ClassVar[str] = ERR_DISCRETIZER_REQUIRED
