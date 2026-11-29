"""No position sizer is registered under the requested key."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_UNKNOWN_POSITION_SIZER
from app.exceptions.domain_error import DomainError


class UnknownPositionSizerError(DomainError):
    code: ClassVar[str] = ERR_UNKNOWN_POSITION_SIZER
