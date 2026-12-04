"""A condition names a column the feature frame does not hold."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_UNKNOWN_RULE_COLUMN
from app.exceptions.domain_error import DomainError


class UnknownRuleColumnError(DomainError):
    code: ClassVar[str] = ERR_UNKNOWN_RULE_COLUMN
