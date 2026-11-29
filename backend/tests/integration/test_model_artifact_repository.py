"""S-6.17's artifact store against a real temporary directory: AC-ml-4's
digest half, plus the two refusals that keep a stored location from becoming a
filesystem primitive.

The corruption case rewrites one byte of the written file rather than
constructing a mismatched location, because that is the failure the digest
exists for: a file that has changed since it was written.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from app.constants.learners import LEARNER_KEY_Q_LEARNING, LEARNER_KEY_RANDOM_FOREST
from app.exceptions.model_artifact_corrupt_error import ModelArtifactCorruptError
from app.exceptions.unsupported_artifact_version_error import UnsupportedArtifactVersionError
from app.models.api.artifact_location import ArtifactLocation
from app.models.api.trained_artifact import (
    MAXIMUM_ARTIFACT_FORMAT_VERSION,
    TrainedArtifact,
)
from app.repositories.file_system_model_artifact_repository import (
    FileSystemModelArtifactRepository,
)

pytestmark = pytest.mark.integration

STRATEGY_VERSION_ID = 41
FEATURE_COLUMNS = ("bollinger", "momentum", "ppo")
BUY_THRESHOLD = 0.0123
SELL_THRESHOLD = -0.0098
TRAINED_ROWS = 377
TRAVERSAL_PATH = "../../escaped.npz"
FLIPPED_BYTE_INDEX = 0
BYTE_MASK = 0xFF


@pytest.fixture
def repository(tmp_path: Path) -> FileSystemModelArtifactRepository:
    return FileSystemModelArtifactRepository(tmp_path / "artifacts")


def forest_artifact() -> TrainedArtifact:
    return TrainedArtifact(
        learner_key=LEARNER_KEY_RANDOM_FOREST,
        learner_state={
            "bags": np.asarray(2),
            "task": np.asarray("classification"),
            "tree_0": np.asarray([[-1.0, 1.0, np.nan, np.nan]]),
            "tree_1": np.asarray([[0.0, 0.5, 1.0, 2.0], [-1.0, -1.0, np.nan, np.nan]]),
        },
        feature_columns=FEATURE_COLUMNS,
        discretizer_edges=None,
        buy_threshold=BUY_THRESHOLD,
        sell_threshold=SELL_THRESHOLD,
        trained_rows=TRAINED_ROWS,
    )


def test_a_saved_artifact_loads_back_unchanged(
    repository: FileSystemModelArtifactRepository,
) -> None:
    artifact = forest_artifact()

    location = repository.save(artifact, STRATEGY_VERSION_ID)
    loaded = repository.load(location)

    assert location.relative_path.startswith(f"{STRATEGY_VERSION_ID}/")
    assert location.relative_path.endswith(".npz")
    assert len(location.sha256) == 64
    assert loaded.learner_key == artifact.learner_key
    assert loaded.feature_columns == FEATURE_COLUMNS
    assert loaded.trained_rows == TRAINED_ROWS
    assert (loaded.buy_threshold, loaded.sell_threshold) == (BUY_THRESHOLD, SELL_THRESHOLD)
    assert loaded.format_version == MAXIMUM_ARTIFACT_FORMAT_VERSION
    assert loaded.discretizer_edges is None
    assert set(loaded.learner_state) == set(artifact.learner_state)
    for name, value in artifact.learner_state.items():
        np.testing.assert_array_equal(np.asarray(loaded.learner_state[name]), np.asarray(value))


def test_discretizer_edges_survive_the_round_trip(
    repository: FileSystemModelArtifactRepository,
) -> None:
    """The column order is the mixed-radix order, so it is what the archive
    stores rather than a sorted key list."""
    edges = {"momentum": np.asarray([-0.2, 0.0, 0.3]), "bollinger": np.asarray([0.1, 0.9])}
    artifact = TrainedArtifact(
        learner_key=LEARNER_KEY_Q_LEARNING,
        learner_state={"q_table": np.zeros((4, 3))},
        feature_columns=("momentum", "bollinger"),
        discretizer_edges=edges,
        buy_threshold=0.0,
        sell_threshold=0.0,
        trained_rows=TRAINED_ROWS,
    )

    loaded = repository.load(repository.save(artifact, STRATEGY_VERSION_ID))

    assert loaded.discretizer_edges is not None
    assert list(loaded.discretizer_edges) == ["momentum", "bollinger"]
    np.testing.assert_array_equal(loaded.discretizer_edges["momentum"], edges["momentum"])


def test_a_single_flipped_byte_is_refused(
    repository: FileSystemModelArtifactRepository, tmp_path: Path
) -> None:
    """AC-ml-4's digest half."""
    location = repository.save(forest_artifact(), STRATEGY_VERSION_ID)
    path = tmp_path / "artifacts" / location.relative_path
    payload = bytearray(path.read_bytes())
    payload[FLIPPED_BYTE_INDEX] ^= BYTE_MASK
    path.write_bytes(bytes(payload))

    with pytest.raises(ModelArtifactCorruptError) as raised:
        repository.load(location)

    assert raised.value.error_code == "ERR_MODEL_ARTIFACT_CORRUPT"
    assert raised.value.details["reason"] == "digest_mismatch"
    assert raised.value.details["expected_sha256"] == location.sha256


def test_a_location_outside_the_artifact_directory_is_refused(
    repository: FileSystemModelArtifactRepository,
) -> None:
    """Paths are composed from the version id and a uuid4, so a traversing
    relative path can only arrive from a tampered row - and it never reaches
    the filesystem (S-14)."""
    location = ArtifactLocation(relative_path=TRAVERSAL_PATH, sha256="0" * 64)

    with pytest.raises(ModelArtifactCorruptError) as raised:
        repository.load(location)

    assert raised.value.details["reason"] == "path_outside_artifact_directory"


def test_a_newer_format_version_is_refused(
    repository: FileSystemModelArtifactRepository,
) -> None:
    artifact = TrainedArtifact(
        learner_key=LEARNER_KEY_RANDOM_FOREST,
        learner_state={"tree_0": np.asarray([[-1.0, 1.0, np.nan, np.nan]])},
        feature_columns=FEATURE_COLUMNS,
        discretizer_edges=None,
        buy_threshold=BUY_THRESHOLD,
        sell_threshold=SELL_THRESHOLD,
        trained_rows=TRAINED_ROWS,
        format_version=MAXIMUM_ARTIFACT_FORMAT_VERSION + 1,
    )
    location = repository.save(artifact, STRATEGY_VERSION_ID)

    with pytest.raises(UnsupportedArtifactVersionError) as raised:
        repository.load(location)

    assert raised.value.error_code == "ERR_ARTIFACT_VERSION_UNSUPPORTED"
    assert raised.value.details["format_version"] == MAXIMUM_ARTIFACT_FORMAT_VERSION + 1


def test_a_missing_file_is_refused(repository: FileSystemModelArtifactRepository) -> None:
    """S-15.4's orphan case from the other side: the row exists, the file does
    not, and the reader says so instead of raising an OSError."""
    location = repository.save(forest_artifact(), STRATEGY_VERSION_ID)
    missing = ArtifactLocation(
        relative_path=f"{STRATEGY_VERSION_ID}/absent.npz", sha256=location.sha256
    )

    with pytest.raises(ModelArtifactCorruptError) as raised:
        repository.load(missing)

    assert raised.value.details["reason"] == "artifact_file_missing"
