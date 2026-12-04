"""Two periods that intersect."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_WINDOW_OVERLAP
from app.exceptions.domain_error import DomainError


class OverlappingWindowError(DomainError):
    code: ClassVar[str] = ERR_WINDOW_OVERLAP
