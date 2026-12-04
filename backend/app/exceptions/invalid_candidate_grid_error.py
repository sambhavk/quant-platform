"""The candidate values named for a search do not match what it varies."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_CANDIDATE_GRID_INVALID
from app.exceptions.domain_error import DomainError


class InvalidCandidateGridError(DomainError):
    code: ClassVar[str] = ERR_CANDIDATE_GRID_INVALID
