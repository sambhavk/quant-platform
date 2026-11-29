"""No hyperparameter search method is registered for a learner family."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_UNKNOWN_SEARCH_METHOD
from app.exceptions.domain_error import DomainError


class UnknownSearchMethodError(DomainError):
    code: ClassVar[str] = ERR_UNKNOWN_SEARCH_METHOD
