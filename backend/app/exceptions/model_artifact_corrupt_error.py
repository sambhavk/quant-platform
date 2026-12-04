"""A model artifact file does not match the digest recorded for it."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_MODEL_ARTIFACT_CORRUPT
from app.exceptions.domain_error import DomainError


class ModelArtifactCorruptError(DomainError):
    code: ClassVar[str] = ERR_MODEL_ARTIFACT_CORRUPT
