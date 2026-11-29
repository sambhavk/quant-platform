"""PostgresSearchRunRepository against a real database (S-6.22.8, S-7.12).

The circular foreign key is the behaviour under test: the run is inserted with
a null recommended_trial_id, the trials are inserted, then the run is pointed
at the recommended one, all in one transaction. The partial unique index that
allows one recommended trial per run only exists in Postgres, so the database
is real.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date

import pytest
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session, sessionmaker

from app.constants.learners import LEARNER_KEY_RANDOM_FOREST
from app.constants.search import STANDARD_ERROR_MULTIPLE
from app.constants.simulation import METRIC_KEY_SHARPE_RATIO
from app.constants.strategies import STRATEGY_KIND_ML
from app.exceptions.search_run_not_found_error import SearchRunNotFoundError
from app.models.api.search_run_record import SearchRunRecord
from app.models.api.strategy_summary import StrategySummary
from app.models.api.strategy_version_summary import StrategyVersionSummary
from app.models.api.trial_result import TrialResult
from app.models.orm.hyperparameter_search_trial import HyperparameterSearchTrial
from app.repositories.postgres_search_run_repository import PostgresSearchRunRepository
from app.repositories.postgres_strategy_repository import PostgresStrategyRepository
from tests.integration.test_strategy_repository import delete_strategy_graph

SEED = 17
MISSING_ID = 10_000_000
SEARCH_KEY = "leaf_size_bag_count_grid"
TRAINING_START = date(2015, 1, 1)
TRAINING_END = date(2021, 12, 31)
VALIDATION_START = date(2022, 1, 17)
VALIDATION_END = date(2023, 12, 29)
REPEAT_COUNT = 2
CANDIDATE_COUNT = 3
BEST_MEAN = 0.912
RUNNER_UP_MEAN = 0.871
STANDARD_ERROR = 0.041
BEST_VALUES = (0.88, 0.95)
RUNNER_UP_VALUES = (0.80, 0.92)
FAILED_VALUES: tuple[float, ...] = ()
BEST_RANK = 1
RUNNER_UP_RANK = 2
BEST_HYPERPARAMETERS = {"leaf_size": 12, "bags": 30}
RUNNER_UP_HYPERPARAMETERS = {"leaf_size": 20, "bags": 30}
FAILED_HYPERPARAMETERS = {"leaf_size": 50, "bags": 30}
ONE_RECOMMENDED_TRIAL = 1
EXPECTED_TRIAL_COUNT = 3
EXPECTED_RUN_COUNT = 1


@pytest.fixture
def strategy_symbol(migrated_engine: Engine, seeded_symbol: int) -> Iterator[int]:
    delete_strategy_graph(migrated_engine)
    yield seeded_symbol
    delete_strategy_graph(migrated_engine)


@pytest.fixture
def repository(session_factory: sessionmaker[Session]) -> PostgresSearchRunRepository:
    return PostgresSearchRunRepository(session_factory)


@pytest.fixture
def strategy_version_id(session_factory: sessionmaker[Session], strategy_symbol: int) -> int:
    created = PostgresStrategyRepository(session_factory).create_with_first_version(
        StrategySummary(name="Search owner", kind=STRATEGY_KIND_ML, symbol_id=strategy_symbol),
        StrategyVersionSummary(
            config={},
            resolved_parameters={},
            seed=SEED,
            training_start=TRAINING_START,
            training_end=TRAINING_END,
            validation_start=VALIDATION_START,
            validation_end=VALIDATION_END,
        ),
    )
    version_id = created.versions[0].id
    assert version_id is not None
    return version_id


def record_of(strategy_version_id: int) -> SearchRunRecord:
    """Three trials: the recommendation, a runner-up, and one whose every
    repeat raised, which is recorded with a null mean and no rank."""
    return SearchRunRecord(
        strategy_version_id=strategy_version_id,
        learner_key=LEARNER_KEY_RANDOM_FOREST,
        search_key=SEARCH_KEY,
        objective_key=METRIC_KEY_SHARPE_RATIO,
        training_start=TRAINING_START,
        training_end=TRAINING_END,
        validation_start=VALIDATION_START,
        validation_end=VALIDATION_END,
        repeat_count=REPEAT_COUNT,
        candidate_count=CANDIDATE_COUNT,
        abandoned_early=False,
        standard_error_multiple=STANDARD_ERROR_MULTIPLE,
        seed=SEED,
        trials=(
            TrialResult(
                hyperparameters=RUNNER_UP_HYPERPARAMETERS,
                objective_values=RUNNER_UP_VALUES,
                objective_mean=RUNNER_UP_MEAN,
                objective_standard_error=STANDARD_ERROR,
                is_within_band=True,
                rank=RUNNER_UP_RANK,
            ),
            TrialResult(
                hyperparameters=BEST_HYPERPARAMETERS,
                objective_values=BEST_VALUES,
                objective_mean=BEST_MEAN,
                objective_standard_error=STANDARD_ERROR,
                is_within_band=True,
                is_recommended=True,
                rank=BEST_RANK,
            ),
            TrialResult(
                hyperparameters=FAILED_HYPERPARAMETERS,
                objective_values=FAILED_VALUES,
            ),
        ),
    )


def test_save_points_the_run_at_the_single_recommended_trial(
    repository: PostgresSearchRunRepository,
    session_factory: sessionmaker[Session],
    strategy_version_id: int,
) -> None:
    saved = repository.save(record_of(strategy_version_id))

    assert saved.id is not None
    with session_factory() as session:
        recommended = session.execute(
            select(HyperparameterSearchTrial.id, HyperparameterSearchTrial.hyperparameters).where(
                HyperparameterSearchTrial.search_run_id == saved.id,
                HyperparameterSearchTrial.is_recommended.is_(True),
            )
        ).all()
        total = session.execute(
            select(HyperparameterSearchTrial.id).where(
                HyperparameterSearchTrial.search_run_id == saved.id
            )
        ).all()
    assert len(recommended) == ONE_RECOMMENDED_TRIAL
    assert len(total) == EXPECTED_TRIAL_COUNT
    assert saved.recommended_trial_id == recommended[0][0]
    assert recommended[0][1] == BEST_HYPERPARAMETERS


def test_save_keeps_the_failed_trial_and_ranks_the_others_first(
    repository: PostgresSearchRunRepository, strategy_version_id: int
) -> None:
    saved = repository.save(record_of(strategy_version_id))
    assert saved.id is not None

    reloaded = repository.get(saved.id)

    assert [trial.rank for trial in reloaded.trials] == [BEST_RANK, RUNNER_UP_RANK, None]
    assert reloaded.trials[-1].objective_mean is None
    assert reloaded.trials[-1].objective_values == FAILED_VALUES
    assert reloaded.recommended is not None
    assert reloaded.recommended.hyperparameters == BEST_HYPERPARAMETERS
    assert reloaded.objective_key == METRIC_KEY_SHARPE_RATIO


def test_get_raises_for_an_unknown_search_run(
    repository: PostgresSearchRunRepository,
) -> None:
    with pytest.raises(SearchRunNotFoundError):
        repository.get(MISSING_ID)


def test_get_trial_returns_the_trials_own_search_run_id(
    repository: PostgresSearchRunRepository, strategy_version_id: int
) -> None:
    saved = repository.save(record_of(strategy_version_id))
    assert saved.recommended_trial_id is not None

    search_run_id, trial = repository.get_trial(saved.recommended_trial_id)

    assert search_run_id == saved.id
    assert trial.is_recommended
    assert trial.hyperparameters == BEST_HYPERPARAMETERS


def test_get_trial_raises_for_an_unknown_trial(
    repository: PostgresSearchRunRepository,
) -> None:
    with pytest.raises(SearchRunNotFoundError):
        repository.get_trial(MISSING_ID)


def test_list_for_version_returns_the_runs_with_their_trials(
    repository: PostgresSearchRunRepository, strategy_version_id: int
) -> None:
    repository.save(record_of(strategy_version_id))

    runs = repository.list_for_version(strategy_version_id)

    assert len(runs) == EXPECTED_RUN_COUNT
    assert len(runs[0].trials) == EXPECTED_TRIAL_COUNT
