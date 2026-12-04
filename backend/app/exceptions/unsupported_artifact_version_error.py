"""A model artifact was written by a newer format than this build reads."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_ARTIFACT_VERSION_UNSUPPORTED
from app.exceptions.domain_error import DomainError


class UnsupportedArtifactVersionError(DomainError):
    code: ClassVar[str] = ERR_ARTIFACT_VERSION_UNSUPPORTED
