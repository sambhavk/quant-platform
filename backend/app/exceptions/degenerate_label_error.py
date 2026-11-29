"""A training window produced too few rows or a missing label class."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_DEGENERATE_LABELS
from app.exceptions.domain_error import DomainError


class DegenerateLabelError(DomainError):
    code: ClassVar[str] = ERR_DEGENERATE_LABELS
