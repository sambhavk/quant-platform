"""A fit request supplying both a trial and explicit hyperparameters, or neither."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_AMBIGUOUS_FIT_SOURCE
from app.exceptions.domain_error import DomainError


class AmbiguousFitSourceError(DomainError):
    code: ClassVar[str] = ERR_AMBIGUOUS_FIT_SOURCE
