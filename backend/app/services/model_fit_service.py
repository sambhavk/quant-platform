"""Turn a confirmed trial into the one artifact that will be backtested
(S-6.24).

The refit spans training plus validation by default, because the user has
chosen the combination and the remaining question is the best model that
combination can give. The gate can ask for training only instead, which keeps
the validation period out of sample at the cost of the data in it (S-25.2
G-5). The cost is recorded rather than hidden: the validation period is
in-sample for this artifact, the trial's stored score describes the
training-only fit the search measured, and `fitted_on` is what lets a run
screen say so (D-16, RK-12).
"""

from __future__ import annotations

import time
from datetime import date
from decimal import Decimal

from numpy.random import default_rng

from app.config.logging_config import get_logger
from app.constants.log_events import MODEL_FIT_CONFIRMED
from app.constants.search import (
    FITTED_ON_TRAINING,
    SELECTION_MODE_MANUAL,
    SELECTION_MODE_RECOMMENDED,
    SELECTION_MODE_USER_OVERRIDE,
)
from app.domain.learners.learner_definition import LearnerDefinition
from app.domain.learners.learner_registry import LearnerRegistry
from app.domain.learners.learner_serializer_registry import LearnerSerializerRegistry
from app.domain.strategies.strategy_kind_registry import StrategyKindRegistry
from app.exceptions.ambiguous_fit_source_error import AmbiguousFitSourceError
from app.exceptions.search_run_version_mismatch_error import SearchRunVersionMismatchError
from app.exceptions.training_not_applicable_error import TrainingNotApplicableError
from app.exceptions.trial_not_in_search_error import TrialNotInSearchError
from app.exceptions.validation_period_required_error import ValidationPeriodRequiredError
from app.models.api.ml_strategy_config import MLStrategyConfig
from app.models.api.model_fit_request import ModelFitRequest
from app.models.api.strategy_version_view import StrategyVersionView
from app.models.api.trained_artifact import TrainedArtifact
from app.models.api.trained_model_record import TrainedModelRecord
from app.models.api.training_frames import TrainingFrames
from app.repositories.model_artifact_repository import ModelArtifactRepository
from app.repositories.search_run_repository import SearchRunRepository
from app.repositories.strategy_read_repository import StrategyReadRepository
from app.repositories.trained_model_repository import TrainedModelRepository
from app.services.learner_construction import construct_learner
from app.services.parameter_resolver import ParameterResolver
from app.services.progress_reporter import ProgressReporter
from app.services.training_data_builder import TrainingDataBuilder

logger = get_logger(__name__)

FEATURES_BUILT_PROGRESS = 0.4
FITTED_PROGRESS = 0.8
COMPLETE_PROGRESS = 1.0
SECONDS_PRECISION = 3


class ModelFitService:
    def __init__(
        self,
        strategy_read_repository: StrategyReadRepository,
        strategy_kind_registry: StrategyKindRegistry,
        learner_registry: LearnerRegistry,
        serializer_registry: LearnerSerializerRegistry,
        training_data_builder: TrainingDataBuilder,
        artifact_repository: ModelArtifactRepository,
        trained_model_repository: TrainedModelRepository,
        search_run_repository: SearchRunRepository,
    ) -> None:
        self._strategy_read_repository = strategy_read_repository
        self._strategy_kind_registry = strategy_kind_registry
        self._learner_registry = learner_registry
        self._serializer_registry = serializer_registry
        self._training_data_builder = training_data_builder
        self._artifact_repository = artifact_repository
        self._trained_model_repository = trained_model_repository
        self._search_run_repository = search_run_repository

    def fit_confirmed(
        self, request: ModelFitRequest, progress: ProgressReporter, seed: int
    ) -> TrainedModelRecord:
        view = self._strategy_read_repository.get_version_view(request.strategy_version_id)
        config = self._require_fittable(view)
        definition = self._learner_registry.get(config.learner_key)
        hyperparameters, selection_mode, trial_id = self._confirmed_hyperparameters(
            request, view, definition
        )

        frames = self._training_data_builder.build(
            view,
            self._required(view.training_start, view, "training_start"),
            self._fit_end(view, request.fitted_on),
            fit_discretizer=True,
        )
        progress.report(FEATURES_BUILT_PROGRESS)

        started_at = time.monotonic()
        learner = construct_learner(definition, dict(hyperparameters), default_rng(seed))
        learner.add_evidence(frames.features, frames.labels)
        training_seconds = Decimal(str(round(time.monotonic() - started_at, SECONDS_PRECISION)))
        progress.report(FITTED_PROGRESS)

        record = self._persist(
            view=view,
            definition=definition,
            learner=learner,
            frames=frames,
            hyperparameters=hyperparameters,
            selection_mode=selection_mode,
            trial_id=trial_id,
            search_run_id=request.search_run_id,
            training_seconds=training_seconds,
            fitted_on=request.fitted_on,
        )
        progress.report(COMPLETE_PROGRESS)
        logger.bind(
            strategy_version_id=view.strategy_version_id,
            trained_model_id=record.id,
            selection_mode=selection_mode,
        ).info(MODEL_FIT_CONFIRMED)
        return record

    def _fit_end(self, view: StrategyVersionView, fitted_on: str) -> date:
        """Training only stops at the training end; training and validation
        runs on to the validation end. The gate offers both, because refitting
        on validation buys data at the cost of making the trial's score
        in-sample for the artifact (D-16)."""
        if fitted_on == FITTED_ON_TRAINING:
            return self._required(view.training_end, view, "training_end")
        return self._required(view.validation_end, view, "validation_end")

    # --- validation --------------------------------------------------------

    def _require_fittable(self, view: StrategyVersionView) -> MLStrategyConfig:
        if not self._strategy_kind_registry.get(view.kind).requires_training:
            raise TrainingNotApplicableError(
                details={"strategy_version_id": view.strategy_version_id, "kind": view.kind}
            )
        return MLStrategyConfig.model_validate(view.config)

    def _confirmed_hyperparameters(
        self,
        request: ModelFitRequest,
        view: StrategyVersionView,
        definition: LearnerDefinition,
    ) -> tuple[dict[str, int | float], str, int | None]:
        """Exactly one source, and a trial must belong both to the search it
        names and to this version - otherwise one version's search result
        could be fitted onto another."""
        has_trial = request.trial_id is not None
        has_explicit = request.hyperparameters is not None
        if has_trial == has_explicit:
            raise AmbiguousFitSourceError(
                details={
                    "trial_id": request.trial_id,
                    "hyperparameters_supplied": has_explicit,
                }
            )
        if has_explicit:
            return self._validated_override(request, definition), SELECTION_MODE_MANUAL, None
        return self._confirmed_trial(request, view)

    def _validated_override(
        self, request: ModelFitRequest, definition: LearnerDefinition
    ) -> dict[str, int | float]:
        """A hand-entered override goes through the same resolver and the same
        declared bounds as any other parameter (S-6.8)."""
        resolver = ParameterResolver(lambda _key: definition.parameters)
        resolved = resolver.resolve(definition.key, request.hyperparameters or {})
        return {
            name: parameter.value
            for name, parameter in resolved.items()
            if isinstance(parameter.value, int | float)
        }

    def _confirmed_trial(
        self, request: ModelFitRequest, view: StrategyVersionView
    ) -> tuple[dict[str, int | float], str, int | None]:
        trial_id = request.trial_id
        if trial_id is None or request.search_run_id is None:
            raise AmbiguousFitSourceError(
                details={"reason": "a trial needs the search run it belongs to"}
            )
        owning_search_run_id, trial = self._search_run_repository.get_trial(trial_id)
        if owning_search_run_id != request.search_run_id:
            raise TrialNotInSearchError(
                details={
                    "trial_id": trial_id,
                    "search_run_id": request.search_run_id,
                    "actual_search_run_id": owning_search_run_id,
                }
            )
        search_run = self._search_run_repository.get(request.search_run_id)
        if search_run.strategy_version_id != view.strategy_version_id:
            raise SearchRunVersionMismatchError(
                details={
                    "search_run_id": request.search_run_id,
                    "search_run_version_id": search_run.strategy_version_id,
                    "requested_version_id": view.strategy_version_id,
                }
            )
        mode = (
            SELECTION_MODE_RECOMMENDED
            if search_run.recommended_trial_id == trial_id
            else SELECTION_MODE_USER_OVERRIDE
        )
        hyperparameters = {
            name: value
            for name, value in trial.hyperparameters.items()
            if isinstance(value, int | float)
        }
        return hyperparameters, mode, trial_id

    # --- persistence -------------------------------------------------------

    def _persist(
        self,
        view: StrategyVersionView,
        definition: LearnerDefinition,
        learner: object,
        frames: TrainingFrames,
        hyperparameters: dict[str, int | float],
        selection_mode: str,
        trial_id: int | None,
        search_run_id: int | None,
        training_seconds: Decimal,
        fitted_on: str,
    ) -> TrainedModelRecord:
        serializer = self._serializer_registry.get(definition.key)
        artifact = TrainedArtifact(
            learner_key=definition.key,
            learner_state=serializer.to_state(learner),
            feature_columns=frames.feature_columns,
            discretizer_edges=frames.discretizer_edges,
            buy_threshold=frames.buy_threshold,
            sell_threshold=frames.sell_threshold,
            trained_rows=frames.row_count,
        )
        location = self._artifact_repository.save(artifact, view.strategy_version_id)
        return self._trained_model_repository.insert_superseding(
            TrainedModelRecord(
                id=0,
                strategy_version_id=view.strategy_version_id,
                learner_key=definition.key,
                artifact_path=location.relative_path,
                artifact_sha256=location.sha256,
                artifact_format_version=artifact.format_version,
                feature_columns=frames.feature_columns,
                trained_rows=frames.row_count,
                selection_mode=selection_mode,
                fitted_on=fitted_on,
                hyperparameters=dict(hyperparameters),
                training_seconds=training_seconds,
                buy_threshold=frames.buy_threshold,
                sell_threshold=frames.sell_threshold,
                search_run_id=search_run_id,
                selected_trial_id=trial_id,
            )
        )

    @staticmethod
    def _required(bound: date | None, view: StrategyVersionView, name: str) -> date:
        if bound is None:
            raise ValidationPeriodRequiredError(
                details={"strategy_version_id": view.strategy_version_id, "missing": name}
            )
        return bound
