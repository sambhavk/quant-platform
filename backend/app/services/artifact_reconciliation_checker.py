"""The artifact-reconciliation guard check of S-15.4.

A `trained_models` row and the file it names are written in two steps, so the
two can disagree: a fit job that died between `save` and the row insert leaves
a file nobody references (S-9.5), and a file edited or lost under the store
leaves a row nothing can load. This check reports both directions and a third,
a file whose bytes no longer hash to the stored digest.

It raises nothing and deletes nothing. An orphan file is reported rather than
removed, because deleting a user's model file on a check is not this tool's
decision.
"""

from __future__ import annotations

from app.models.api.artifact_reconciliation_report import ArtifactReconciliationReport
from app.models.api.stored_artifact import StoredArtifact
from app.repositories.model_artifact_repository import ModelArtifactRepository
from app.repositories.trained_model_repository import TrainedModelRepository


class ArtifactReconciliationChecker:
    def __init__(
        self,
        trained_model_repository: TrainedModelRepository,
        artifact_repository: ModelArtifactRepository,
    ) -> None:
        self._trained_model_repository = trained_model_repository
        self._artifact_repository = artifact_repository

    def reconcile(self) -> ArtifactReconciliationReport:
        stored = self._trained_model_repository.list_stored_artifacts()
        missing: list[StoredArtifact] = []
        mismatched: list[StoredArtifact] = []
        for artifact in stored:
            digest = self._artifact_repository.digest_of(artifact.location.relative_path)
            if digest is None:
                missing.append(artifact)
            elif digest != artifact.location.sha256:
                mismatched.append(artifact)
        return ArtifactReconciliationReport(
            missing_files=tuple(missing),
            digest_mismatches=tuple(mismatched),
            orphan_files=self._orphan_files(stored),
        )

    def _orphan_files(self, stored: tuple[StoredArtifact, ...]) -> tuple[str, ...]:
        referenced = {artifact.location.relative_path for artifact in stored}
        return tuple(
            relative
            for relative in self._artifact_repository.list_relative_paths()
            if relative not in referenced
        )
