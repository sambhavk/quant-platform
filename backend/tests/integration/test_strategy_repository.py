"""PostgresStrategyRepository against a real database (S-7.5, S-6.16).

The database is never mocked: the partial unique index on the name, the
one-way archive and the version numbering are the behaviours under test, and
none of them exists outside Postgres.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.constants.strategies import STRATEGY_KIND_ML
from app.domain.exchanges.nse_exchange_adapter import NseExchangeAdapter
from app.exceptions.strategy_already_archived_error import StrategyAlreadyArchivedError
from app.exceptions.strategy_name_taken_error import StrategyNameTakenError
from app.exceptions.strategy_not_found_error import StrategyNotFoundError
from app.exceptions.strategy_version_not_found_error import StrategyVersionNotFoundError
from app.models.api.strategy_summary import StrategySummary
from app.models.api.strategy_version_summary import StrategyVersionSummary
from app.repositories.postgres_strategy_repository import PostgresStrategyRepository
from tests.conftest import SEEDED_SYMBOL

STRATEGY_NAME = "Bollinger reversion"
OTHER_STRATEGY_NAME = "Momentum"
SEED = 7
MISSING_ID = 10_000_000
TRAINING_START = date(2015, 1, 1)
TRAINING_END = date(2021, 12, 31)
VALIDATION_START = date(2022, 1, 17)
VALIDATION_END = date(2023, 12, 29)
SECOND_VERSION_NUMBER = 2
EXPECTED_VERSION_COUNT = 2
EXPECTED_STRATEGY_COUNT = 2
LARGE_PAGE_LIMIT = 10
PAGE_LIMIT = 1
PAGE_OFFSET = 1

DELETE_STRATEGY_GRAPH = (
    "DELETE FROM backtest_runs",
    "DELETE FROM trained_models",
    "DELETE FROM hyperparameter_search_runs",
    "UPDATE strategies SET current_version_id = NULL",
    "DELETE FROM strategy_versions",
    "DELETE FROM strategies",
)


def delete_strategy_graph(engine: Engine) -> None:
    with engine.begin() as connection:
        for statement in DELETE_STRATEGY_GRAPH:
            connection.execute(text(statement))


@pytest.fixture
def strategy_symbol(migrated_engine: Engine, seeded_symbol: int) -> Iterator[int]:
    """Cleans the strategy graph around the case, and after the case but
    before the symbol itself is removed, because strategies.symbol_id is
    ON DELETE RESTRICT."""
    delete_strategy_graph(migrated_engine)
    yield seeded_symbol
    delete_strategy_graph(migrated_engine)


@pytest.fixture
def repository(session_factory: sessionmaker[Session]) -> PostgresStrategyRepository:
    return PostgresStrategyRepository(session_factory)


def strategy_of(symbol_id: int, name: str = STRATEGY_NAME) -> StrategySummary:
    return StrategySummary(
        name=name, kind=STRATEGY_KIND_ML, symbol_id=symbol_id, description="A test strategy"
    )


def version_of(seed: int = SEED) -> StrategyVersionSummary:
    return StrategyVersionSummary(
        config={"learner_key": "random_forest"},
        resolved_parameters={"learner": {"leaf_size": {"value": 5}}},
        seed=seed,
        training_start=TRAINING_START,
        training_end=TRAINING_END,
        validation_start=VALIDATION_START,
        validation_end=VALIDATION_END,
    )


def test_create_points_current_version_at_the_first_version(
    repository: PostgresStrategyRepository, strategy_symbol: int
) -> None:
    created = repository.create(strategy_of(strategy_symbol), version_of())

    assert created.id is not None
    assert len(created.versions) == 1
    assert created.versions[0].version_number == 1
    assert created.current_version_id == created.versions[0].id
    assert created.symbol == SEEDED_SYMBOL


def test_add_version_assigns_the_next_number_and_moves_the_pointer(
    repository: PostgresStrategyRepository, strategy_symbol: int
) -> None:
    created = repository.create(strategy_of(strategy_symbol), version_of())
    assert created.id is not None

    added = repository.add_version(created.id, version_of(seed=SEED + 1))

    assert added.version_number == SECOND_VERSION_NUMBER
    reloaded = repository.get_with_versions(created.id)
    assert reloaded.current_version_id == added.id
    assert len(reloaded.versions) == EXPECTED_VERSION_COUNT
    assert [version.version_number for version in reloaded.versions] == [
        SECOND_VERSION_NUMBER,
        1,
    ]


def test_get_version_view_returns_the_joined_symbol_and_exchange(
    repository: PostgresStrategyRepository,
    strategy_symbol: int,
    exchange_adapter: NseExchangeAdapter,
) -> None:
    created = repository.create(strategy_of(strategy_symbol), version_of())
    version_id = created.versions[0].id
    assert version_id is not None

    view = repository.get_version_view(version_id)

    assert view.symbol == SEEDED_SYMBOL
    assert view.exchange_key == exchange_adapter.key
    assert view.kind == STRATEGY_KIND_ML
    assert view.symbol_id == strategy_symbol
    assert view.seed == SEED
    assert view.has_stored_periods


def test_get_version_view_raises_for_an_unknown_version(
    repository: PostgresStrategyRepository,
) -> None:
    with pytest.raises(StrategyVersionNotFoundError):
        repository.get_version_view(MISSING_ID)


def test_get_with_versions_raises_for_an_unknown_strategy(
    repository: PostgresStrategyRepository,
) -> None:
    with pytest.raises(StrategyNotFoundError):
        repository.get_with_versions(MISSING_ID)


def test_add_version_raises_for_an_unknown_strategy(
    repository: PostgresStrategyRepository,
) -> None:
    with pytest.raises(StrategyNotFoundError):
        repository.add_version(MISSING_ID, version_of())


def test_archiving_twice_is_refused(
    repository: PostgresStrategyRepository, strategy_symbol: int
) -> None:
    created = repository.create(strategy_of(strategy_symbol), version_of())
    assert created.id is not None

    archived = repository.archive(created.id)
    assert archived.archived_at is not None

    with pytest.raises(StrategyAlreadyArchivedError):
        repository.archive(created.id)


def test_a_duplicate_active_name_is_refused(
    repository: PostgresStrategyRepository, strategy_symbol: int
) -> None:
    repository.create(strategy_of(strategy_symbol), version_of())

    with pytest.raises(StrategyNameTakenError):
        repository.create(strategy_of(strategy_symbol), version_of())


def test_the_name_of_an_archived_strategy_can_be_used_again(
    repository: PostgresStrategyRepository, strategy_symbol: int
) -> None:
    """The unique index is partial on archived_at IS NULL, so archiving frees
    the name."""
    created = repository.create(strategy_of(strategy_symbol), version_of())
    assert created.id is not None
    repository.archive(created.id)

    recreated = repository.create(strategy_of(strategy_symbol), version_of())

    assert recreated.id != created.id
    assert recreated.name == STRATEGY_NAME


def test_list_strategies_pages_and_hides_archived_rows(
    repository: PostgresStrategyRepository, strategy_symbol: int
) -> None:
    first = repository.create(strategy_of(strategy_symbol), version_of())
    repository.create(strategy_of(strategy_symbol, OTHER_STRATEGY_NAME), version_of())
    assert first.id is not None

    page = repository.list_strategies(limit=PAGE_LIMIT, offset=PAGE_OFFSET)
    assert [summary.name for summary in page] == [STRATEGY_NAME]

    repository.archive(first.id)
    active = repository.list_strategies(limit=LARGE_PAGE_LIMIT, offset=0)
    archived_included = repository.list_strategies(
        limit=LARGE_PAGE_LIMIT, offset=0, include_archived=True
    )

    assert [summary.name for summary in active] == [OTHER_STRATEGY_NAME]
    assert len(archived_included) == EXPECTED_STRATEGY_COUNT


def test_a_strategy_can_be_created_with_no_version_at_all(
    session_factory: sessionmaker[Session], strategy_symbol: int
) -> None:
    """Decision D-A: the draft row exists, its current version pointer is null
    and the aggregates say zero."""
    repository = PostgresStrategyRepository(session_factory)

    created = repository.create(strategy_of(strategy_symbol))

    assert created.current_version_id is None
    assert created.versions == ()
    aggregates = repository.list_aggregates([created.id or 0])[created.id or 0]
    assert aggregates.version_count == 0
    assert aggregates.latest_version_id is None
    assert aggregates.pinned_indicator_config_ids == ()


def test_the_first_saved_version_of_a_draft_is_version_one(
    session_factory: sessionmaker[Session], strategy_symbol: int
) -> None:
    repository = PostgresStrategyRepository(session_factory)
    created = repository.create(strategy_of(strategy_symbol))

    saved = repository.add_version(created.id or 0, version_of())

    assert saved.version_number == 1
    assert repository.get_with_versions(created.id or 0).current_version_id == saved.id
