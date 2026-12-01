"""Where a trained model's bytes are kept (S-6.17, S-24.8).

The abstraction exists so an object store or a database blob is a drop-in
replacement chosen in build_dependencies, not a key in a request: a user does
not pick a storage backend per run. It writes and reads files only - the
trained_models row is the fit service's job, which is why save hands back a
location instead of an identifier.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from app.models.api.artifact_location import ArtifactLocation
from app.models.api.trained_artifact import TrainedArtifact


class ModelArtifactRepository(ABC):
    @abstractmethod
    def save(self, artifact: TrainedArtifact, strategy_version_id: int) -> ArtifactLocation:
        """Writes the artifact and returns its relative path and digest."""

    @abstractmethod
    def load(self, location: ArtifactLocation) -> TrainedArtifact:
        """Reads the artifact back, proving the bytes against the digest."""

    @abstractmethod
    def list_relative_paths(self) -> tuple[str, ...]:
        """Every artifact the store holds, store-relative and sorted. The
        reconciliation check of S-15.4 needs it to find a file no row
        references, which no single location can reveal."""

    @abstractmethod
    def size_in_bytes(self, relative_path: str) -> int | None:
        """How large the stored file is, or None when it is not there. The
        Storage tab adds these up, and a missing file has no size rather than
        a size of zero (S-25.2 G-6)."""

    @abstractmethod
    def delete(self, relative_path: str) -> None:
        """Removes the file. Silent when it is already gone, because the only
        caller deletes a file the walk just reported."""

    @abstractmethod
    def digest_of(self, relative_path: str) -> str | None:
        """The digest of the stored bytes, or None when the store holds no
        such artifact. It answers rather than raises because the check asks
        about a path it already suspects is gone."""
