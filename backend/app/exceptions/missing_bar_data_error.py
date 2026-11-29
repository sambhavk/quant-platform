"""A symbol has no stored bar inside the requested range."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_NO_BAR_DATA
from app.exceptions.domain_error import DomainError


class MissingBarDataError(DomainError):
    code: ClassVar[str] = ERR_NO_BAR_DATA
