"""The database did not accept a connection."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_DATABASE_UNAVAILABLE
from app.exceptions.domain_error import DomainError


class DatabaseUnavailableError(DomainError):
    code: ClassVar[str] = ERR_DATABASE_UNAVAILABLE
