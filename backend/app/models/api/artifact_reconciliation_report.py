"""What one artifact reconciliation pass found (S-15.4).

Three categories, each a disagreement between a trained_models row and the
artifact store: a row whose file is gone, a row whose file no longer hashes to
the stored digest, and a file no row references. The report carries them
rather than raising, because an orphan file is reported and never deleted.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.models.api.stored_artifact import StoredArtifact


@dataclass(frozen=True, slots=True)
class ArtifactReconciliationReport:
    missing_files: tuple[StoredArtifact, ...]
    digest_mismatches: tuple[StoredArtifact, ...]
    orphan_files: tuple[str, ...]

    @property
    def is_reconciled(self) -> bool:
        return not (self.missing_files or self.digest_mismatches or self.orphan_files)
