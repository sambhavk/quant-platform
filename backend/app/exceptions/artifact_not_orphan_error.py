"""A deletion asked for an artifact a trained_models row still references."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_ARTIFACT_NOT_ORPHAN
from app.exceptions.domain_error import DomainError


class ArtifactNotOrphanError(DomainError):
    code: ClassVar[str] = ERR_ARTIFACT_NOT_ORPHAN
