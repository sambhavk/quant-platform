"""No trial of a search produced a finite objective."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_SEARCH_DEGENERATE
from app.exceptions.domain_error import DomainError


class SearchDegenerateError(DomainError):
    code: ClassVar[str] = ERR_SEARCH_DEGENERATE
