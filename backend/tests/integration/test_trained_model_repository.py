"""PostgresTrainedModelRepository against a real database (S-6.17.4/5, S-7.6).

The partial unique index allowing one row per version with a null
superseded_at is the invariant under test: calling insert_superseding twice
must leave exactly one active row, which only a real Postgres can show.
"""

from __future__ import annotations

from collections.abc import Iterator
from decimal import Decimal

import pytest
from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session, sessionmaker

from app.constants.learners import LEARNER_KEY_RANDOM_FOREST
from app.constants.search import FITTED_ON_TRAINING_AND_VALIDATION, SELECTION_MODE_RECOMMENDED
from app.constants.strategies import STRATEGY_KIND_ML
from app.exceptions.trained_model_missing_error import TrainedModelMissingError
from app.models.api.strategy_summary import StrategySummary
from app.models.api.strategy_version_summary import StrategyVersionSummary
from app.models.api.trained_model_record import TrainedModelRecord
from app.models.orm.trained_model import TrainedModel
from app.repositories.postgres_strategy_repository import PostgresStrategyRepository
from app.repositories.postgres_trained_model_repository import PostgresTrainedModelRepository
from tests.integration.test_strategy_repository import delete_strategy_graph

SEED = 13
MISSING_ID = 10_000_000
FIRST_DIGEST = "a" * 64
SECOND_DIGEST = "b" * 64
FIRST_PATH = "4/first.npz"
SECOND_PATH = "4/second.npz"
FEATURE_COLUMNS = ("bollinger_percent_b", "momentum")
TRAINED_ROWS = 1200
TRAINING_SECONDS = Decimal("18.402")
BUY_THRESHOLD = 0.02
SELL_THRESHOLD = -0.02
HYPERPARAMETERS = {"leaf_size": 12, "bags": 30}
ARTIFACT_FORMAT_VERSION = 1
# TrainedModelRecord.id is not optional; the database assigns the real one, so
# an unsaved record carries this placeholder.
UNASSIGNED_ID = 0
ONE_ACTIVE_ROW = 1
EXPECTED_ARTIFACT_COUNT = 2


@pytest.fixture
def strategy_symbol(migrated_engine: Engine, seeded_symbol: int) -> Iterator[int]:
    delete_strategy_graph(migrated_engine)
    yield seeded_symbol
    delete_strategy_graph(migrated_engine)


@pytest.fixture
def repository(session_factory: sessionmaker[Session]) -> PostgresTrainedModelRepository:
    return PostgresTrainedModelRepository(session_factory)


@pytest.fixture
def strategy_version_id(session_factory: sessionmaker[Session], strategy_symbol: int) -> int:
    created = PostgresStrategyRepository(session_factory).create_with_first_version(
        StrategySummary(name="Artifact owner", kind=STRATEGY_KIND_ML, symbol_id=strategy_symbol),
        StrategyVersionSummary(config={}, resolved_parameters={}, seed=SEED),
    )
    version_id = created.versions[0].id
    assert version_id is not None
    return version_id


def record_of(strategy_version_id: int, digest: str, artifact_path: str) -> TrainedModelRecord:
    return TrainedModelRecord(
        id=UNASSIGNED_ID,
        strategy_version_id=strategy_version_id,
        learner_key=LEARNER_KEY_RANDOM_FOREST,
        artifact_path=artifact_path,
        artifact_sha256=digest,
        artifact_format_version=ARTIFACT_FORMAT_VERSION,
        feature_columns=FEATURE_COLUMNS,
        trained_rows=TRAINED_ROWS,
        selection_mode=SELECTION_MODE_RECOMMENDED,
        fitted_on=FITTED_ON_TRAINING_AND_VALIDATION,
        hyperparameters=HYPERPARAMETERS,
        training_seconds=TRAINING_SECONDS,
        buy_threshold=BUY_THRESHOLD,
        sell_threshold=SELL_THRESHOLD,
    )


def test_insert_superseding_twice_leaves_exactly_one_active_row(
    repository: PostgresTrainedModelRepository,
    session_factory: sessionmaker[Session],
    strategy_version_id: int,
) -> None:
    first = repository.insert_superseding(record_of(strategy_version_id, FIRST_DIGEST, FIRST_PATH))
    second = repository.insert_superseding(
        record_of(strategy_version_id, SECOND_DIGEST, SECOND_PATH)
    )

    with session_factory() as session:
        active_rows = session.execute(
            select(func.count())
            .select_from(TrainedModel)
            .where(
                TrainedModel.strategy_version_id == strategy_version_id,
                TrainedModel.superseded_at.is_(None),
            )
        ).scalar_one()
    assert active_rows == ONE_ACTIVE_ROW

    active = repository.active_for_version(strategy_version_id)
    assert active is not None
    assert active.id == second.id
    assert active.superseded_at is None
    assert repository.get(first.id).superseded_at is not None


def test_active_for_version_is_none_before_any_fit(
    repository: PostgresTrainedModelRepository, strategy_version_id: int
) -> None:
    assert repository.active_for_version(strategy_version_id) is None


def test_get_raises_for_an_unknown_artifact(
    repository: PostgresTrainedModelRepository,
) -> None:
    with pytest.raises(TrainedModelMissingError):
        repository.get(MISSING_ID)


def test_insert_superseding_round_trips_the_record(
    repository: PostgresTrainedModelRepository, strategy_version_id: int
) -> None:
    stored = repository.insert_superseding(record_of(strategy_version_id, FIRST_DIGEST, FIRST_PATH))

    assert stored.feature_columns == FEATURE_COLUMNS
    assert stored.hyperparameters == HYPERPARAMETERS
    assert stored.training_seconds == TRAINING_SECONDS
    assert stored.buy_threshold == BUY_THRESHOLD
    assert stored.created_at is not None


def test_list_for_version_returns_every_artifact_newest_first(
    repository: PostgresTrainedModelRepository, strategy_version_id: int
) -> None:
    repository.insert_superseding(record_of(strategy_version_id, FIRST_DIGEST, FIRST_PATH))
    newest = repository.insert_superseding(
        record_of(strategy_version_id, SECOND_DIGEST, SECOND_PATH)
    )

    records = repository.list_for_version(strategy_version_id)

    assert len(records) == EXPECTED_ARTIFACT_COUNT
    assert records[0].id == newest.id
