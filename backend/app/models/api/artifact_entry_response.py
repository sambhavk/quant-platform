"""One row of the Storage tab's artifact list (S-25.2 G-6).

`state` is the whole point of the row: an artifact that matches its digest, one
that has been superseded by a later fit, one whose file has gone, one whose
file no longer hashes to what was recorded, and a file no row references at
all. The first two are rows the reconciliation walk passes over; the last
three are what it reports.

An orphan has no trained_models row, so everything that comes from one is
unset on it.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ArtifactEntryResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    relative_path: str
    state: str
    bytes: int | None = None
    trained_model_id: int | None = None
    strategy_version_label: str | None = None
    learner_key: str | None = None
    artifact_sha256: str | None = None
    saved_at: datetime | None = None
