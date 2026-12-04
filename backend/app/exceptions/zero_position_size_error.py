"""The position sizer returned zero shares for a non-zero target position."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_ZERO_POSITION_SIZE
from app.exceptions.domain_error import DomainError


class ZeroPositionSizeError(DomainError):
    code: ClassVar[str] = ERR_ZERO_POSITION_SIZE
