"""A plugin key stored in Postgres has no registered implementation."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_REGISTRY_INCONSISTENT
from app.exceptions.domain_error import DomainError


class RegistryInconsistentError(DomainError):
    code: ClassVar[str] = ERR_REGISTRY_INCONSISTENT
