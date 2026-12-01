"""What the Storage tab shows about the model artifact store (S-15.4,
S-25.2 G-6).

`ArtifactReconciliationChecker` already decides what disagrees with what; it
reports and never deletes, which is the rule the Storage tab inherits. This
service turns that report plus the trained_models inventory into the list the
screen prints, and is the only place allowed to remove a file - and only a
file the walk has just called an orphan.

The walk is a filesystem crawl plus one digest per artifact, so it is a read
the screen asks for and never something a list endpoint does on the side.
"""

from __future__ import annotations

from app.constants.jobs import JOB_TYPE_MODEL_FIT
from app.constants.learners import (
    ARTIFACT_STATE_DIGEST_MISMATCH,
    ARTIFACT_STATE_FILE_MISSING,
    ARTIFACT_STATE_MATCHES,
    ARTIFACT_STATE_ORPHAN,
    ARTIFACT_STATE_SUPERSEDED,
    STRATEGY_VERSION_LABEL,
)
from app.exceptions.artifact_not_orphan_error import ArtifactNotOrphanError
from app.exceptions.artifact_write_in_flight_error import ArtifactWriteInFlightError
from app.models.api.artifact_entry_response import ArtifactEntryResponse
from app.models.api.artifact_inventory_row import ArtifactInventoryRow
from app.models.api.artifact_store_response import ArtifactStoreResponse
from app.repositories.job_repository import JobRepository
from app.repositories.model_artifact_repository import ModelArtifactRepository
from app.repositories.trained_model_repository import TrainedModelRepository
from app.services.artifact_reconciliation_checker import ArtifactReconciliationChecker

NO_BYTES = 0
NO_JOBS = 0


class ArtifactStoreService:
    def __init__(
        self,
        checker: ArtifactReconciliationChecker,
        trained_model_repository: TrainedModelRepository,
        artifact_repository: ModelArtifactRepository,
        job_repository: JobRepository,
    ) -> None:
        self._checker = checker
        self._trained_model_repository = trained_model_repository
        self._artifact_repository = artifact_repository
        self._job_repository = job_repository

    def describe(self) -> ArtifactStoreResponse:
        report = self._checker.reconcile()
        missing = {artifact.location.relative_path for artifact in report.missing_files}
        mismatched = {artifact.location.relative_path for artifact in report.digest_mismatches}
        entries = [
            self._entry(row, missing, mismatched)
            for row in self._trained_model_repository.list_inventory()
        ]
        entries.extend(self._orphan(relative_path) for relative_path in report.orphan_files)
        return ArtifactStoreResponse(
            file_count=sum(1 for entry in entries if entry.bytes is not None),
            total_bytes=sum(entry.bytes or NO_BYTES for entry in entries),
            is_reconciled=report.is_reconciled,
            entries=entries,
        )

    def delete_orphan(self, relative_path: str) -> None:
        """Only an orphan, and only after the walk has said so. The check
        reports and never deletes on its own; this is the one deliberate
        deletion, and it refuses anything a row still references - including a
        superseded one, which is what a run made last month was measured on.

        It also refuses while any model fit is unfinished. A fit writes its
        file before inserting the row that references it, so during that gap
        the new artifact is genuinely unreferenced and the walk calls it an
        orphan: deleting it then would leave the fit pointing at a file that
        is gone.
        """
        in_flight = self._job_repository.count_unfinished(JOB_TYPE_MODEL_FIT)
        if in_flight > NO_JOBS:
            raise ArtifactWriteInFlightError(
                details={"relative_path": relative_path, "model_fit_jobs_in_flight": in_flight}
            )
        if relative_path not in self._checker.reconcile().orphan_files:
            raise ArtifactNotOrphanError(details={"relative_path": relative_path})
        self._artifact_repository.delete(relative_path)

    def _entry(
        self, row: ArtifactInventoryRow, missing: set[str], mismatched: set[str]
    ) -> ArtifactEntryResponse:
        return ArtifactEntryResponse(
            relative_path=row.relative_path,
            state=self._state(row, missing, mismatched),
            bytes=self._artifact_repository.size_in_bytes(row.relative_path),
            trained_model_id=row.trained_model_id,
            strategy_version_label=STRATEGY_VERSION_LABEL.format(
                strategy_name=row.strategy_name, version_number=row.version_number
            ),
            learner_key=row.learner_key,
            artifact_sha256=row.artifact_sha256,
            saved_at=row.saved_at,
        )

    @staticmethod
    def _state(row: ArtifactInventoryRow, missing: set[str], mismatched: set[str]) -> str:
        """A disagreement outranks a supersession: a superseded artifact whose
        file has gone is still a missing file, and saying "superseded" would
        hide it."""
        if row.relative_path in missing:
            return ARTIFACT_STATE_FILE_MISSING
        if row.relative_path in mismatched:
            return ARTIFACT_STATE_DIGEST_MISMATCH
        if row.superseded_at is not None:
            return ARTIFACT_STATE_SUPERSEDED
        return ARTIFACT_STATE_MATCHES

    def _orphan(self, relative_path: str) -> ArtifactEntryResponse:
        return ArtifactEntryResponse(
            relative_path=relative_path,
            state=ARTIFACT_STATE_ORPHAN,
            bytes=self._artifact_repository.size_in_bytes(relative_path),
        )
