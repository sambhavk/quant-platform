"""One trained_models row as the artifact reconciliation check reads it
(S-15.4): which row it is and where its artifact is meant to be."""

from __future__ import annotations

from dataclasses import dataclass

from app.models.api.artifact_location import ArtifactLocation


@dataclass(frozen=True, slots=True)
class StoredArtifact:
    trained_model_id: int
    location: ArtifactLocation
