"""A design matrix has too few rows to solve."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_DEGENERATE_DESIGN_MATRIX
from app.exceptions.domain_error import DomainError


class DegenerateDesignMatrixError(DomainError):
    code: ClassVar[str] = ERR_DEGENERATE_DESIGN_MATRIX
