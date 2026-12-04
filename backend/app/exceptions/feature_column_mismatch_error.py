"""Evaluation feature columns differ from the trained set."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_FEATURE_MISMATCH
from app.exceptions.domain_error import DomainError


class FeatureColumnMismatchError(DomainError):
    code: ClassVar[str] = ERR_FEATURE_MISMATCH
