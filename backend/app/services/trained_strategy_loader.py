"""Rebuild the trained half of an ML strategy from its stored artifact
(S-6.16 step 2, S-6.17).

The artifact carries the learner's fitted state, the feature columns, the
discretizer's bin edges and the label thresholds. All four have to come back
from the file rather than be recomputed: a backtest that re-derived any of
them would be scoring a different model from the one that was fitted.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import cast

import numpy as np

from app.constants.learners import LEARNER_KEY_LINEAR_REGRESSION
from app.domain.labeling.feature_discretizer import FeatureDiscretizer
from app.domain.labeling.quantile_discretizer import QuantileDiscretizer
from app.domain.learners.learner import Learner
from app.domain.learners.learner_definition import LearnerDefinition
from app.domain.learners.learner_registry import LearnerRegistry
from app.domain.learners.learner_serializer_registry import LearnerSerializerRegistry
from app.exceptions.discretizer_required_error import DiscretizerRequiredError
from app.exceptions.feature_column_mismatch_error import FeatureColumnMismatchError
from app.exceptions.trained_model_missing_error import TrainedModelMissingError
from app.models.api.artifact_location import ArtifactLocation
from app.models.api.label_thresholds import LabelThresholds
from app.models.api.strategy_version_view import StrategyVersionView
from app.models.api.trained_artifact import TrainedArtifact
from app.models.api.trained_model_record import TrainedModelRecord
from app.repositories.model_artifact_repository import ModelArtifactRepository
from app.repositories.trained_model_repository import TrainedModelRepository


@dataclass(frozen=True, slots=True)
class LoadedModel:
    record: TrainedModelRecord
    learner: Learner
    definition: LearnerDefinition
    discretizer: FeatureDiscretizer | None
    label_thresholds: LabelThresholds | None


class TrainedStrategyLoader:
    def __init__(
        self,
        trained_model_repository: TrainedModelRepository,
        artifact_repository: ModelArtifactRepository,
        learner_registry: LearnerRegistry,
        serializer_registry: LearnerSerializerRegistry,
    ) -> None:
        self._trained_model_repository = trained_model_repository
        self._artifact_repository = artifact_repository
        self._learner_registry = learner_registry
        self._serializer_registry = serializer_registry

    def load_active(
        self, view: StrategyVersionView, expected_columns: tuple[str, ...]
    ) -> LoadedModel:
        record = self._trained_model_repository.active_for_version(view.strategy_version_id)
        if record is None:
            raise TrainedModelMissingError(
                details={"strategy_version_id": view.strategy_version_id}
            )
        artifact = self._artifact_repository.load(
            ArtifactLocation(relative_path=record.artifact_path, sha256=record.artifact_sha256)
        )
        if artifact.feature_columns != expected_columns:
            raise FeatureColumnMismatchError(
                details={
                    "expected_columns": list(expected_columns),
                    "artifact_columns": list(artifact.feature_columns),
                    "trained_model_id": record.id,
                }
            )
        definition = self._learner_registry.get(record.learner_key)
        serializer = self._serializer_registry.get(record.learner_key)
        # TrainedArtifact.learner_state is declared wider than any serializer
        # produces (S-6.17 gives it scalars as well as arrays), so the cast
        # narrows it back to what to_state actually wrote.
        learner_state = cast("Mapping[str, np.ndarray]", artifact.learner_state)
        learner = serializer.from_state(learner_state, record.hyperparameters)
        return LoadedModel(
            record=record,
            learner=learner,
            definition=definition,
            discretizer=self._restore_discretizer(definition, artifact.discretizer_edges),
            label_thresholds=self._thresholds(definition, artifact),
        )

    @staticmethod
    def _restore_discretizer(
        definition: LearnerDefinition, edges: dict[str, np.ndarray] | None
    ) -> FeatureDiscretizer | None:
        if not definition.requires_discretized_features:
            return None
        if not edges:
            raise DiscretizerRequiredError(
                details={"learner_key": definition.key, "reason": "artifact_has_no_edges"}
            )
        discretizer = QuantileDiscretizer()
        discretizer.restore(edges)
        return discretizer

    @staticmethod
    def _thresholds(
        definition: LearnerDefinition, artifact: TrainedArtifact
    ) -> LabelThresholds | None:
        """Only a family that predicts a continuous value needs thresholds to
        become a position; a classifier and a Q-learner already predict one."""
        if definition.key != LEARNER_KEY_LINEAR_REGRESSION:
            return None
        return LabelThresholds(
            buy_threshold=artifact.buy_threshold, sell_threshold=artifact.sell_threshold
        )
