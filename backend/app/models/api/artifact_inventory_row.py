"""One trained_models row as the Storage tab reads it (S-25.2 G-6).

Richer than `StoredArtifact`, which the reconciliation check uses: the screen
prints which version and learner an artifact belongs to, when it was written
and whether it has been superseded, and none of that is a reconciliation
concern. Separate rather than wider, so the check keeps reading exactly what
it needs.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class ArtifactInventoryRow:
    trained_model_id: int
    strategy_version_id: int
    strategy_name: str
    version_number: int
    learner_key: str
    relative_path: str
    artifact_sha256: str
    saved_at: datetime | None = None
    superseded_at: datetime | None = None
