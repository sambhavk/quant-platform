"""A rule tree is deeper than the maximum depth."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_RULE_TOO_DEEP
from app.exceptions.domain_error import DomainError


class RuleDepthExceededError(DomainError):
    code: ClassVar[str] = ERR_RULE_TOO_DEEP
