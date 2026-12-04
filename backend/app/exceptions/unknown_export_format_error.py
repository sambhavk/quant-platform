"""An export format with no registered exporter."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_UNKNOWN_EXPORT_FORMAT
from app.exceptions.domain_error import DomainError


class UnknownExportFormatError(DomainError):
    code: ClassVar[str] = ERR_UNKNOWN_EXPORT_FORMAT
