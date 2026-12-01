"""A preview names two configurations of the same indicator."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_DUPLICATE_PREVIEW_LAYER
from app.exceptions.domain_error import DomainError


class DuplicatePreviewLayerError(DomainError):
    code: ClassVar[str] = ERR_DUPLICATE_PREVIEW_LAYER
