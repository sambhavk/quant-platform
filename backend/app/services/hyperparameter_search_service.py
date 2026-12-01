"""Run one family's hyperparameter search (S-6.22).

It owns everything every method shares — fitting a candidate, scoring it on
validation, repeating it, computing the band, persisting the trials and
reporting progress — so a family member contributes only its own enumeration
and stopping rule (D-14).

What it deliberately does not do: write a trained_models row or touch the
artifact store. A search produces trials and a recommendation; the artifact is
written only after the user confirms one (R-21, D-15).
"""

from __future__ import annotations

import time
from collections.abc import Mapping, Sequence
from datetime import date
from decimal import Decimal

from numpy.random import Generator, default_rng

from app.config.logging_config import get_logger
from app.constants.log_events import SEARCH_CANDIDATE_COMPLETED, SEARCH_RECOMMENDED
from app.constants.search import STANDARD_ERROR_MULTIPLE
from app.domain.labeling.feature_discretizer import FeatureDiscretizer
from app.domain.labeling.quantile_discretizer import QuantileDiscretizer
from app.domain.learners.learner_definition import LearnerDefinition
from app.domain.learners.learner_registry import LearnerRegistry
from app.domain.search.candidate_grid import HyperparameterValue
from app.domain.search.hyperparameter_search import HyperparameterSearch
from app.domain.search.hyperparameter_search_registry import HyperparameterSearchRegistry
from app.domain.strategies.strategy_kind_registry import StrategyKindRegistry
from app.exceptions.discretizer_required_error import DiscretizerRequiredError
from app.exceptions.search_degenerate_error import SearchDegenerateError
from app.exceptions.training_not_applicable_error import TrainingNotApplicableError
from app.exceptions.validation_period_required_error import ValidationPeriodRequiredError
from app.models.api.ml_strategy_config import MLStrategyConfig
from app.models.api.period_inputs import PeriodInputs
from app.models.api.resolved_parameter import ResolvedParameter
from app.models.api.search_run_record import SearchRunRecord
from app.models.api.strategy_version_view import StrategyVersionView
from app.models.api.training_frames import TrainingFrames
from app.models.api.trial_result import TrialResult
from app.repositories.search_run_repository import SearchRunRepository
from app.repositories.strategy_read_repository import StrategyReadRepository
from app.services.indicator_spec_assembler import assemble_indicator_specs
from app.services.learner_construction import construct_learner
from app.services.progress_reporter import ProgressReporter
from app.services.search_progress_counters import SearchProgressCounters
from app.services.training_data_builder import TrainingDataBuilder
from app.services.trial_failure_recorder import TrialFailureRecorder
from app.services.trial_statistics import summarize_repeats
from app.services.validation_scorer import ScoringPlan, ValidationScorer

logger = get_logger(__name__)

# The last trial's index, counting from the number of trials run.
FIRST_TRIAL_OFFSET = 1


class HyperparameterSearchService:
    def __init__(
        self,
        strategy_read_repository: StrategyReadRepository,
        strategy_kind_registry: StrategyKindRegistry,
        search_registry: HyperparameterSearchRegistry,
        learner_registry: LearnerRegistry,
        training_data_builder: TrainingDataBuilder,
        validation_scorer: ValidationScorer,
        search_run_repository: SearchRunRepository,
        starting_capital: Decimal,
    ) -> None:
        self._strategy_read_repository = strategy_read_repository
        self._strategy_kind_registry = strategy_kind_registry
        self._search_registry = search_registry
        self._learner_registry = learner_registry
        self._training_data_builder = training_data_builder
        self._validation_scorer = validation_scorer
        self._search_run_repository = search_run_repository
        self._starting_capital = starting_capital

    def run(
        self,
        strategy_version_id: int,
        progress: ProgressReporter,
        seed: int,
        search_key: str | None = None,
        candidate_grid: Mapping[str, Sequence[HyperparameterValue]] | None = None,
    ) -> SearchRunRecord:
        """`search_key` names which of the family's methods to run, and None
        means its own. The opt-out is a registered member that enumerates one
        candidate, so nothing here branches on whether a search is happening
        (S-25.2 G-5).

        `candidate_grid` names the value sets to vary over, and is bound
        unconditionally: a method with nothing to vary returns itself, so the
        caller's grid needs no test for which family this is either."""
        view = self._strategy_read_repository.get_version_view(strategy_version_id)
        config = self._require_searchable(view)
        definition = self._learner_registry.get(config.learner_key)
        search = (
            self._method(config.learner_key, search_key)
            .bind_candidate_grid(candidate_grid or {})
            .bind_resolved_hyperparameters(self._resolved_hyperparameters(view, config.learner_key))
        )

        training_frames = self._training_data_builder.build(
            view, self._training_start(view), self._training_end(view), fit_discretizer=True
        )
        plan = self._scoring_plan(view, config, definition, training_frames)
        # Passed down rather than held on self: it belongs to this run, and a
        # service instance that outlived one run would otherwise report a
        # previous search's failure.
        failures = TrialFailureRecorder()
        trials, abandoned_early = self._evaluate_candidates(
            search, definition, training_frames, plan, progress, seed, failures
        )
        ranked = search.rank_trials(trials)
        self._require_a_finite_objective(ranked, view, search, failures)
        recommended = search.recommend(ranked)
        marked = self._mark_recommended(ranked, recommended)
        logger.bind(
            strategy_version_id=strategy_version_id,
            search_key=search.search_key,
            recommended=recommended.hyperparameters,
        ).info(SEARCH_RECOMMENDED)
        return self._search_run_repository.save(
            SearchRunRecord(
                strategy_version_id=strategy_version_id,
                learner_key=search.learner_key,
                search_key=search.search_key,
                objective_key=self._validation_scorer.objective_key,
                training_start=self._training_start(view),
                training_end=self._training_end(view),
                validation_start=self._validation_start(view),
                validation_end=self._validation_end(view),
                repeat_count=search.repeat_count,
                candidate_count=len(marked),
                abandoned_early=abandoned_early,
                standard_error_multiple=STANDARD_ERROR_MULTIPLE,
                seed=seed,
                trials=marked,
            )
        )

    def _method(self, learner_key: str, search_key: str | None) -> HyperparameterSearch:
        if search_key is None:
            return self._search_registry.get(learner_key)
        return self._search_registry.get_by_search_key(learner_key, search_key)

    # --- preparation -------------------------------------------------------

    def _require_searchable(self, view: StrategyVersionView) -> MLStrategyConfig:
        """Two refusals, both before any compute: a strategy kind with nothing
        to train, and an ML version with no validation period to score on."""
        if not self._strategy_kind_registry.get(view.kind).requires_training:
            raise TrainingNotApplicableError(
                details={"strategy_version_id": view.strategy_version_id, "kind": view.kind}
            )
        if view.validation_start is None or view.validation_end is None:
            raise ValidationPeriodRequiredError(
                details={"strategy_version_id": view.strategy_version_id}
            )
        return MLStrategyConfig.model_validate(view.config)

    def _scoring_plan(
        self,
        view: StrategyVersionView,
        config: MLStrategyConfig,
        definition: LearnerDefinition,
        training_frames: TrainingFrames,
    ) -> ScoringPlan:
        """The validation frames are built once here, and the discretizer is
        the one fitted on training rows: that is what stops a candidate from
        being scored against bin edges its own rows helped choose (S-6.22.3)."""
        indicator_specs = assemble_indicator_specs(config.indicators, view.resolved_parameters)
        inputs: PeriodInputs = self._validation_scorer.prepare(
            view, self._validation_start(view), self._validation_end(view), indicator_specs
        )
        return ScoringPlan(
            view=view,
            definition=definition,
            inputs=inputs,
            starting_capital=self._starting_capital,
            discretizer=self._training_discretizer(config, definition, training_frames),
        )

    @staticmethod
    def _training_discretizer(
        config: MLStrategyConfig,
        definition: LearnerDefinition,
        training_frames: TrainingFrames,
    ) -> FeatureDiscretizer | None:
        if not definition.requires_discretized_features:
            return None
        if config.discretization is None or training_frames.discretizer_edges is None:
            raise DiscretizerRequiredError(details={"learner_key": definition.key})
        discretizer = QuantileDiscretizer(config.discretization.bin_count)
        discretizer.restore(training_frames.discretizer_edges)
        return discretizer

    # --- the candidate loop ------------------------------------------------

    def _evaluate_candidates(
        self,
        search: HyperparameterSearch,
        definition: LearnerDefinition,
        training_frames: TrainingFrames,
        plan: ScoringPlan,
        progress: ProgressReporter,
        seed: int,
        failures: TrialFailureRecorder,
    ) -> tuple[tuple[TrialResult, ...], bool]:
        candidates = list(search.enumerate_candidates())
        counters = SearchProgressCounters(
            trials_total=len(candidates), repeat_count=search.repeat_count
        )
        trials: list[TrialResult] = []
        abandoned_early = False
        for trial_index, hyperparameters in enumerate(candidates):
            progress.raise_if_cancelled()
            values, fit_seconds = self._evaluate_one(
                search,
                definition,
                training_frames,
                plan,
                hyperparameters,
                trial_index,
                seed,
                progress,
                counters,
                failures,
            )
            mean, standard_error = summarize_repeats(values)
            trials.append(
                TrialResult(
                    hyperparameters=hyperparameters,
                    objective_values=values,
                    objective_mean=mean,
                    objective_standard_error=standard_error,
                )
            )
            logger.bind(
                search_key=search.search_key,
                hyperparameters=hyperparameters,
                objective_mean=mean,
                fit_seconds=round(fit_seconds, 3),
            ).info(SEARCH_CANDIDATE_COMPLETED)
            if search.should_abandon(tuple(trials)):
                abandoned_early = True
                self._report_abandoned(progress, counters, len(trials))
                break
        return tuple(trials), abandoned_early

    @staticmethod
    def _report_abandoned(
        progress: ProgressReporter, counters: SearchProgressCounters, trials_run: int
    ) -> None:
        """One last report with the totals the search really ran. The fraction
        is 1.0, which also takes it past the reporter's throttle - otherwise
        the final counters might never be written at all."""
        final = counters.abandoned_at(trials_run)
        progress.report(*final.after_fit(trials_run - FIRST_TRIAL_OFFSET, final.repeat_count - 1))

    def _evaluate_one(
        self,
        search: HyperparameterSearch,
        definition: LearnerDefinition,
        training_frames: TrainingFrames,
        plan: ScoringPlan,
        hyperparameters: dict[str, int | float],
        trial_index: int,
        seed: int,
        progress: ProgressReporter,
        counters: SearchProgressCounters,
        failures: TrialFailureRecorder,
    ) -> tuple[tuple[float | None, ...], float]:
        """A candidate whose every repeat raises is recorded with no score and
        excluded from ranking rather than failing the whole search: one
        unfittable combination must not cost the user the other fourteen."""
        started_at = time.monotonic()
        values: list[float | None] = []
        for repeat_index in range(search.repeat_count):
            generator = self._generator_for(seed, trial_index, search.repeat_count, repeat_index)
            values.append(
                self._fit_and_score(
                    definition, training_frames, plan, hyperparameters, generator, failures
                )
            )
            # Reported per fit, not per trial: a grid of fifteen candidates
            # fitted five times each would otherwise move the bar once every
            # five fits and never show the "fit 53 / 75" the screen prints.
            progress.report(*counters.after_fit(trial_index, repeat_index))
        return tuple(values), time.monotonic() - started_at

    def _fit_and_score(
        self,
        definition: LearnerDefinition,
        training_frames: TrainingFrames,
        plan: ScoringPlan,
        hyperparameters: dict[str, int | float],
        generator: Generator,
        failures: TrialFailureRecorder,
    ) -> float | None:
        try:
            learner = construct_learner(definition, dict(hyperparameters), generator)
            learner.add_evidence(training_frames.features, training_frames.labels)
            return self._validation_scorer.score(learner, plan)
        except Exception as failure:
            failures.record(failure)
            logger.bind(hyperparameters=hyperparameters).warning(
                SEARCH_CANDIDATE_COMPLETED, exc_info=True
            )
            return None

    @staticmethod
    def _generator_for(
        seed: int, trial_index: int, repeat_count: int, repeat_index: int
    ) -> Generator:
        """Derived from the run's own seed, so the whole search replays
        exactly (R-16) and no two repeats share a stream."""
        return default_rng(seed + trial_index * repeat_count + repeat_index)

    # --- results -----------------------------------------------------------

    @staticmethod
    def _mark_recommended(
        ranked: tuple[TrialResult, ...], recommended: TrialResult
    ) -> tuple[TrialResult, ...]:
        """Exactly one trial carries the recommendation, which the database
        enforces as well (S-7.12)."""
        return tuple(
            TrialResult(
                hyperparameters=trial.hyperparameters,
                objective_values=trial.objective_values,
                objective_mean=trial.objective_mean,
                objective_standard_error=trial.objective_standard_error,
                is_within_band=trial.is_within_band,
                is_recommended=trial.hyperparameters == recommended.hyperparameters,
                rank=trial.rank,
            )
            for trial in ranked
        )

    @staticmethod
    def _require_a_finite_objective(
        ranked: tuple[TrialResult, ...],
        view: StrategyVersionView,
        search: HyperparameterSearch,
        failures: TrialFailureRecorder,
    ) -> None:
        """The refusal carries the first failure a fit raised, because that is
        the answer to the question the refusal provokes: a search where every
        candidate raised the same thing - a window the account cannot fund, a
        design matrix with no variance - says so here rather than only in the
        worker's log."""
        if any(trial.objective_mean is not None for trial in ranked):
            return
        raise SearchDegenerateError(
            details={
                "strategy_version_id": view.strategy_version_id,
                "search_key": search.search_key,
                "candidate_count": len(ranked),
                **failures.reported,
            }
        )

    @staticmethod
    def _resolved_hyperparameters(
        view: StrategyVersionView, owner_key: str
    ) -> dict[str, int | float]:
        owner = view.resolved_parameters.get(owner_key, {})
        resolved: dict[str, int | float] = {}
        for name, entry in owner.items():
            value = ResolvedParameter.model_validate(entry).value
            if isinstance(value, int | float):
                resolved[name] = value
        return resolved

    @staticmethod
    def _training_start(view: StrategyVersionView) -> date:
        return _required(view.training_start, view, "training_start")

    @staticmethod
    def _training_end(view: StrategyVersionView) -> date:
        return _required(view.training_end, view, "training_end")

    @staticmethod
    def _validation_start(view: StrategyVersionView) -> date:
        return _required(view.validation_start, view, "validation_start")

    @staticmethod
    def _validation_end(view: StrategyVersionView) -> date:
        return _required(view.validation_end, view, "validation_end")


def _required(bound: date | None, view: StrategyVersionView, name: str) -> date:
    """An ML version without its periods cannot be searched, and saying which
    bound is missing is more useful than a None flowing into a query."""
    if bound is None:
        raise ValidationPeriodRequiredError(
            details={"strategy_version_id": view.strategy_version_id, "missing": name}
        )
    return bound
