"""The Phase 1 model artifact store: compressed numpy archives on local disk
(S-6.17, S-24.8).

Two properties are deliberate and both are security properties, not
conveniences. Nothing is pickled: the archive holds explicitly named arrays
and `numpy.load` is called with `allow_pickle=False`, so a tampered model file
cannot execute code when a backtest reads it. And every path is composed from
the strategy version id and a server-generated uuid4 and then proved to resolve
inside the artifact directory before any read or write, so a stored location
cannot reach outside the store (S-14).
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from io import BytesIO
from pathlib import Path
from typing import Final
from uuid import uuid4

import numpy

from app.exceptions.model_artifact_corrupt_error import ModelArtifactCorruptError
from app.exceptions.unsupported_artifact_version_error import UnsupportedArtifactVersionError
from app.models.api.artifact_location import ArtifactLocation
from app.models.api.trained_artifact import MAXIMUM_ARTIFACT_FORMAT_VERSION, TrainedArtifact
from app.repositories.model_artifact_repository import ModelArtifactRepository

ARTIFACT_SUFFIX: Final = ".npz"
STRING_DTYPE: Final = numpy.str_

KEY_FORMAT_VERSION: Final = "format_version"
KEY_LEARNER_KEY: Final = "learner_key"
KEY_FEATURE_COLUMNS: Final = "feature_columns"
KEY_BUY_THRESHOLD: Final = "buy_threshold"
KEY_SELL_THRESHOLD: Final = "sell_threshold"
KEY_TRAINED_ROWS: Final = "trained_rows"
KEY_STATE_NAMES: Final = "state_names"
KEY_DISCRETIZER_COLUMNS: Final = "discretizer_columns"
STATE_VALUE_TEMPLATE: Final = "state_value_{index}"
EDGE_VALUE_TEMPLATE: Final = "edge_value_{index}"

# numpy's stub types savez_compressed's keyword arguments as its own flags, so
# the named-array call is reached through a typed alias rather than an ignore.
SAVE_NAMED_ARRAYS: Final[Callable[..., None]] = numpy.savez_compressed

REASON_DIGEST_MISMATCH: Final = "digest_mismatch"
REASON_OUTSIDE_ARTIFACT_DIRECTORY: Final = "path_outside_artifact_directory"
REASON_FILE_MISSING: Final = "artifact_file_missing"

DIGEST_CHUNK_BYTES: Final = 1024 * 1024


class FileSystemModelArtifactRepository(ModelArtifactRepository):
    def __init__(self, artifact_directory: Path) -> None:
        self._artifact_directory = artifact_directory

    def save(self, artifact: TrainedArtifact, strategy_version_id: int) -> ArtifactLocation:
        relative_path = f"{strategy_version_id}/{uuid4()}{ARTIFACT_SUFFIX}"
        path = self._resolved_path(relative_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        buffer = BytesIO()
        SAVE_NAMED_ARRAYS(buffer, **self._to_arrays(artifact))
        payload = buffer.getvalue()
        path.write_bytes(payload)
        return ArtifactLocation(
            relative_path=relative_path, sha256=hashlib.sha256(payload).hexdigest()
        )

    def load(self, location: ArtifactLocation) -> TrainedArtifact:
        path = self._resolved_path(location.relative_path)
        if not path.is_file():
            raise ModelArtifactCorruptError(
                details={
                    "relative_path": location.relative_path,
                    "reason": REASON_FILE_MISSING,
                }
            )
        payload = path.read_bytes()
        self._reject_digest_mismatch(payload, location)
        with numpy.load(BytesIO(payload), allow_pickle=False) as archive:
            return self._from_arrays(archive, location)

    def list_relative_paths(self) -> tuple[str, ...]:
        root = self._artifact_directory
        if not root.is_dir():
            return ()
        return tuple(
            sorted(path.relative_to(root).as_posix() for path in root.rglob("*") if path.is_file())
        )

    def size_in_bytes(self, relative_path: str) -> int | None:
        path = self._path_inside_store(relative_path)
        if path is None or not path.is_file():
            return None
        return path.stat().st_size

    def delete(self, relative_path: str) -> None:
        """Proved to be inside the store before anything is removed, like
        every other path this repository touches (S-14). A path that resolves
        outside is treated as not there rather than followed."""
        path = self._path_inside_store(relative_path)
        if path is None or not path.is_file():
            return
        path.unlink()

    def digest_of(self, relative_path: str) -> str | None:
        path = self._path_inside_store(relative_path)
        if path is None or not path.is_file():
            return None
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            while chunk := handle.read(DIGEST_CHUNK_BYTES):
                digest.update(chunk)
        return digest.hexdigest()

    def _resolved_path(self, relative_path: str) -> Path:
        """A location is proved to stay inside the store before the filesystem
        is touched at all, for a read as much as for a write (S-14)."""
        resolved = self._path_inside_store(relative_path)
        if resolved is None:
            raise ModelArtifactCorruptError(
                details={
                    "relative_path": relative_path,
                    "reason": REASON_OUTSIDE_ARTIFACT_DIRECTORY,
                }
            )
        return resolved

    def _path_inside_store(self, relative_path: str) -> Path | None:
        """None rather than a raise, so a caller that only wants to know
        whether the store owns the path is not made to catch (S-14)."""
        root = self._artifact_directory.resolve()
        resolved = (root / relative_path).resolve()
        return resolved if resolved.is_relative_to(root) else None

    @staticmethod
    def _reject_digest_mismatch(payload: bytes, location: ArtifactLocation) -> None:
        digest = hashlib.sha256(payload).hexdigest()
        if digest != location.sha256:
            raise ModelArtifactCorruptError(
                details={
                    "relative_path": location.relative_path,
                    "reason": REASON_DIGEST_MISMATCH,
                    "expected_sha256": location.sha256,
                    "actual_sha256": digest,
                }
            )

    @staticmethod
    def _to_arrays(artifact: TrainedArtifact) -> dict[str, numpy.ndarray]:
        state_names = tuple(artifact.learner_state)
        arrays: dict[str, numpy.ndarray] = {
            KEY_FORMAT_VERSION: numpy.asarray(artifact.format_version),
            KEY_LEARNER_KEY: numpy.asarray(artifact.learner_key),
            KEY_FEATURE_COLUMNS: numpy.asarray(artifact.feature_columns, dtype=STRING_DTYPE),
            KEY_BUY_THRESHOLD: numpy.asarray(artifact.buy_threshold),
            KEY_SELL_THRESHOLD: numpy.asarray(artifact.sell_threshold),
            KEY_TRAINED_ROWS: numpy.asarray(artifact.trained_rows),
            KEY_STATE_NAMES: numpy.asarray(state_names, dtype=STRING_DTYPE),
        }
        for index, name in enumerate(state_names):
            arrays[STATE_VALUE_TEMPLATE.format(index=index)] = numpy.asarray(
                artifact.learner_state[name]
            )
        edges = artifact.discretizer_edges
        if edges is not None:
            arrays[KEY_DISCRETIZER_COLUMNS] = numpy.asarray(tuple(edges), dtype=STRING_DTYPE)
            for index, column in enumerate(edges):
                arrays[EDGE_VALUE_TEMPLATE.format(index=index)] = numpy.asarray(edges[column])
        return arrays

    def _from_arrays(
        self, archive: numpy.lib.npyio.NpzFile, location: ArtifactLocation
    ) -> TrainedArtifact:
        format_version = int(archive[KEY_FORMAT_VERSION].item())
        self._reject_unsupported_version(format_version, location)
        state_names = self._strings(archive[KEY_STATE_NAMES])
        learner_state: dict[str, numpy.ndarray] = {
            name: archive[STATE_VALUE_TEMPLATE.format(index=index)]
            for index, name in enumerate(state_names)
        }
        return TrainedArtifact(
            learner_key=str(archive[KEY_LEARNER_KEY].item()),
            learner_state=learner_state,
            feature_columns=self._strings(archive[KEY_FEATURE_COLUMNS]),
            discretizer_edges=self._edges(archive),
            buy_threshold=float(archive[KEY_BUY_THRESHOLD].item()),
            sell_threshold=float(archive[KEY_SELL_THRESHOLD].item()),
            trained_rows=int(archive[KEY_TRAINED_ROWS].item()),
            format_version=format_version,
        )

    @staticmethod
    def _reject_unsupported_version(format_version: int, location: ArtifactLocation) -> None:
        """An artifact from a newer build is refused rather than read
        optimistically: its arrays may mean something else."""
        if format_version > MAXIMUM_ARTIFACT_FORMAT_VERSION:
            raise UnsupportedArtifactVersionError(
                details={
                    "relative_path": location.relative_path,
                    "format_version": format_version,
                    "maximum_supported_version": MAXIMUM_ARTIFACT_FORMAT_VERSION,
                }
            )

    @classmethod
    def _edges(cls, archive: numpy.lib.npyio.NpzFile) -> dict[str, numpy.ndarray] | None:
        if KEY_DISCRETIZER_COLUMNS not in archive:
            return None
        columns = cls._strings(archive[KEY_DISCRETIZER_COLUMNS])
        return {
            column: archive[EDGE_VALUE_TEMPLATE.format(index=index)]
            for index, column in enumerate(columns)
        }

    @staticmethod
    def _strings(values: numpy.ndarray) -> tuple[str, ...]:
        return tuple(str(value) for value in values.tolist())
