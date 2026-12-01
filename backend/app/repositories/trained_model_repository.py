"""The trained_models table (S-6.17, S-6.24)."""

from __future__ import annotations

from abc import ABC, abstractmethod

from app.models.api.artifact_inventory_row import ArtifactInventoryRow
from app.models.api.stored_artifact import StoredArtifact
from app.models.api.trained_model_record import TrainedModelRecord


class TrainedModelRepository(ABC):
    @abstractmethod
    def active_for_version(self, strategy_version_id: int) -> TrainedModelRecord | None:
        """The one artifact with no superseded_at, or None when the version has
        never been fitted."""

    @abstractmethod
    def get(self, trained_model_id: int) -> TrainedModelRecord: ...

    @abstractmethod
    def insert_superseding(self, record: TrainedModelRecord) -> TrainedModelRecord:
        """Marks every previous artifact for the version superseded and inserts
        this one, in one transaction: a version has at most one active
        artifact, and that invariant must not have a window where it is false."""

    @abstractmethod
    def list_for_version(self, strategy_version_id: int) -> tuple[TrainedModelRecord, ...]: ...

    @abstractmethod
    def list_inventory(self) -> tuple[ArtifactInventoryRow, ...]:
        """Every artifact row with the strategy and version it belongs to, for
        the Storage tab (S-25.2 G-6). Joined once rather than read per row,
        and ordered newest first, which is the order the screen lists."""

    @abstractmethod
    def list_stored_artifacts(self) -> tuple[StoredArtifact, ...]:
        """Every row's artifact location, by id. The reconciliation check of
        S-15.4 needs the whole table at once and none of the fitted detail a
        TrainedModelRecord carries."""
