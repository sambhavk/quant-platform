"""An orphan deletion asked for while a model fit could still be writing.

An artifact file is written before the row that references it exists, so a
file with no row may be one a running fit is about to record. Deleting it then
would leave that fit pointing at a file that is gone.
"""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_ARTIFACT_WRITE_IN_FLIGHT
from app.exceptions.domain_error import DomainError


class ArtifactWriteInFlightError(DomainError):
    code: ClassVar[str] = ERR_ARTIFACT_WRITE_IN_FLIGHT
