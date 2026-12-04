"""A condition names an operator no registry member provides."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_UNKNOWN_RULE_OPERATOR
from app.exceptions.domain_error import DomainError


class UnknownRuleOperatorError(DomainError):
    code: ClassVar[str] = ERR_UNKNOWN_RULE_OPERATOR
