"""The strategy version has no trained model artifact."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_TRAINED_MODEL_MISSING
from app.exceptions.domain_error import DomainError


class TrainedModelMissingError(DomainError):
    code: ClassVar[str] = ERR_TRAINED_MODEL_MISSING
