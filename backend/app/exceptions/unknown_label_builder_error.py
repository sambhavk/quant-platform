"""A label-builder key has no registered member."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_UNKNOWN_LABEL_BUILDER
from app.exceptions.domain_error import DomainError


class UnknownLabelBuilderError(DomainError):
    code: ClassVar[str] = ERR_UNKNOWN_LABEL_BUILDER
