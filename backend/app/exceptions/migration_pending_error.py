"""The database schema is behind the application's migration head."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_MIGRATION_PENDING
from app.exceptions.domain_error import DomainError


class MigrationPendingError(DomainError):
    code: ClassVar[str] = ERR_MIGRATION_PENDING
