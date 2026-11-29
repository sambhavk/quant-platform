"""The artifact-reconciliation guard check of S-15.4 against a real Postgres
and a real artifact directory.

All three categories are covered, each the way it actually happens: a file
deleted under a row that still references it, a byte flipped under a stored
digest, and a stray file left behind by a fit job that died between `save` and
the row insert (S-9.5). The orphan case also asserts the file is still there
afterwards - the check reports it and never deletes it.
"""

from __future__ import annotations

import hashlib
from collections.abc import Iterator
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.constants.learners import LEARNER_KEY_DECISION_TREE
from app.constants.search import FITTED_ON_TRAINING_AND_VALIDATION, SELECTION_MODE_RECOMMENDED
from app.constants.strategies import STRATEGY_KIND_ML
from app.models.api.strategy_summary import StrategySummary
from app.models.api.strategy_version_summary import StrategyVersionSummary
from app.models.api.trained_model_record import TrainedModelRecord
from app.repositories.file_system_model_artifact_repository import (
    FileSystemModelArtifactRepository,
)
from app.repositories.postgres_strategy_repository import PostgresStrategyRepository
from app.repositories.postgres_trained_model_repository import PostgresTrainedModelRepository
from app.services.artifact_reconciliation_checker import ArtifactReconciliationChecker
from tests.integration.test_strategy_repository import delete_strategy_graph

pytestmark = pytest.mark.integration

SEED = 7
UNASSIGNED_ID = 0
ARTIFACT_FORMAT_VERSION = 1
FEATURE_COLUMNS = ("momentum",)
TRAINED_ROWS = 400
TRAINING_SECONDS = Decimal("1.250")
HYPERPARAMETERS = {"leaf_size": 5}
ARTIFACT_BYTES = b"a stored artifact"
TAMPERED_BYTES = b"A stored artifact"
ORPHAN_BYTES = b"an orphan artifact"
ARTIFACT_FILE_NAME = "model.npz"
ORPHAN_FILE_NAME = "orphan.npz"
MODEL_DIRECTORY_NAME = "models"


@pytest.fixture
def artifact_directory(tmp_path: Path) -> Path:
    directory = tmp_path / MODEL_DIRECTORY_NAME
    directory.mkdir()
    return directory


@pytest.fixture
def strategy_version_id(
    session_factory: sessionmaker[Session], migrated_engine: Engine, seeded_symbol: int
) -> Iterator[int]:
    delete_strategy_graph(migrated_engine)
    created = PostgresStrategyRepository(session_factory).create_with_first_version(
        StrategySummary(name="Reconciled", kind=STRATEGY_KIND_ML, symbol_id=seeded_symbol),
        StrategyVersionSummary(config={}, resolved_parameters={}, seed=SEED),
    )
    version_id = created.versions[0].id
    assert version_id is not None
    yield version_id
    delete_strategy_graph(migrated_engine)


@pytest.fixture
def checker(
    session_factory: sessionmaker[Session], artifact_directory: Path
) -> ArtifactReconciliationChecker:
    return ArtifactReconciliationChecker(
        PostgresTrainedModelRepository(session_factory),
        FileSystemModelArtifactRepository(artifact_directory),
    )


def _write_file(directory: Path, relative_path: str, payload: bytes) -> str:
    path = directory / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)
    return hashlib.sha256(payload).hexdigest()


def _insert_row(
    session_factory: sessionmaker[Session],
    strategy_version_id: int,
    artifact_path: str,
    digest: str,
) -> int:
    saved = PostgresTrainedModelRepository(session_factory).insert_superseding(
        TrainedModelRecord(
            id=UNASSIGNED_ID,
            strategy_version_id=strategy_version_id,
            learner_key=LEARNER_KEY_DECISION_TREE,
            artifact_path=artifact_path,
            artifact_sha256=digest,
            artifact_format_version=ARTIFACT_FORMAT_VERSION,
            feature_columns=FEATURE_COLUMNS,
            trained_rows=TRAINED_ROWS,
            selection_mode=SELECTION_MODE_RECOMMENDED,
            fitted_on=FITTED_ON_TRAINING_AND_VALIDATION,
            hyperparameters=HYPERPARAMETERS,
            training_seconds=TRAINING_SECONDS,
        )
    )
    return saved.id


@pytest.fixture
def stored_artifact(
    session_factory: sessionmaker[Session], artifact_directory: Path, strategy_version_id: int
) -> tuple[int, str]:
    """One row and the file it names, in agreement."""
    relative_path = f"{strategy_version_id}/{ARTIFACT_FILE_NAME}"
    digest = _write_file(artifact_directory, relative_path, ARTIFACT_BYTES)
    return _insert_row(session_factory, strategy_version_id, relative_path, digest), relative_path


def test_a_row_and_its_file_in_agreement_reconcile(
    checker: ArtifactReconciliationChecker, stored_artifact: tuple[int, str]
) -> None:
    report = checker.reconcile()

    assert report.is_reconciled
    assert report.missing_files == ()
    assert report.digest_mismatches == ()
    assert report.orphan_files == ()


def test_a_deleted_file_is_reported_against_its_row(
    checker: ArtifactReconciliationChecker,
    artifact_directory: Path,
    stored_artifact: tuple[int, str],
) -> None:
    trained_model_id, relative_path = stored_artifact
    (artifact_directory / relative_path).unlink()

    report = checker.reconcile()

    assert not report.is_reconciled
    assert [
        (missing.trained_model_id, missing.location.relative_path)
        for missing in report.missing_files
    ] == [(trained_model_id, relative_path)]
    assert report.digest_mismatches == ()
    assert report.orphan_files == ()


def test_a_flipped_byte_is_reported_as_a_digest_mismatch(
    checker: ArtifactReconciliationChecker,
    artifact_directory: Path,
    stored_artifact: tuple[int, str],
) -> None:
    trained_model_id, relative_path = stored_artifact
    (artifact_directory / relative_path).write_bytes(TAMPERED_BYTES)

    report = checker.reconcile()

    assert not report.is_reconciled
    assert [
        (mismatch.trained_model_id, mismatch.location.relative_path)
        for mismatch in report.digest_mismatches
    ] == [(trained_model_id, relative_path)]
    assert report.digest_mismatches[0].location.sha256 == (
        hashlib.sha256(ARTIFACT_BYTES).hexdigest()
    )
    assert report.missing_files == ()
    assert report.orphan_files == ()


def test_a_file_with_no_row_is_reported_and_left_on_disk(
    checker: ArtifactReconciliationChecker,
    artifact_directory: Path,
    stored_artifact: tuple[int, str],
) -> None:
    """An orphan file is what a fit job that died between `save` and the row
    insert leaves behind, and deleting a user's model file on a check is not
    this tool's decision."""
    _, relative_path = stored_artifact
    orphan_relative_path = str(Path(relative_path).parent / ORPHAN_FILE_NAME)
    _write_file(artifact_directory, orphan_relative_path, ORPHAN_BYTES)

    report = checker.reconcile()

    assert not report.is_reconciled
    assert report.orphan_files == (orphan_relative_path,)
    assert report.missing_files == ()
    assert report.digest_mismatches == ()
    assert (artifact_directory / orphan_relative_path).is_file()


def test_an_empty_store_with_no_rows_reconciles(
    checker: ArtifactReconciliationChecker, strategy_version_id: int
) -> None:
    assert checker.reconcile().is_reconciled
