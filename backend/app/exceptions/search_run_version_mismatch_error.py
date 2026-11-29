"""A search run belonging to another strategy version."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_SEARCH_RUN_VERSION_MISMATCH
from app.exceptions.domain_error import DomainError


class SearchRunVersionMismatchError(DomainError):
    code: ClassVar[str] = ERR_SEARCH_RUN_VERSION_MISMATCH
