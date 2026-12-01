"""Shared fixtures. Postgres is real, in a testcontainers container, for every
integration and API case: the database is never mocked, not for a constraint
and not for a query (S-17)."""

from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker
from testcontainers.postgres import PostgresContainer

from app.config.settings import Settings
from app.constants.market import VENDOR_KEY_YFINANCE
from app.dependencies import build_registries
from app.domain.exchanges.exchange_settings import ExchangeSettings
from app.domain.exchanges.nse_exchange_adapter import NseExchangeAdapter
from app.repositories.postgres_daily_bar_repository import PostgresDailyBarRepository
from app.repositories.postgres_indicator_config_repository import (
    PostgresIndicatorConfigRepository,
)
from app.services.indicator_registry_service import IndicatorRegistryService
from app.services.parameter_resolver import ParameterResolver

BACKEND_ROOT = Path(__file__).resolve().parent.parent
POSTGRES_IMAGE = "postgres:16-alpine"
DATABASE_URL_ENV = "QP_DATABASE_URL"
TEST_NAMESPACE_ENV = "TEST_NAMESPACE"
DEFAULT_TEST_NAMESPACE = "local"
SQLALCHEMY_DRIVER = "postgresql+psycopg"
CALENDAR_SOURCE_SYMBOL = "^NSEI"
TRADING_DAYS_PER_YEAR = 252
SEEDED_SYMBOL = "RELIANCE"
SEEDED_VENDOR_SYMBOL = "RELIANCE.NS"


def test_namespace() -> str:
    return os.environ.get(TEST_NAMESPACE_ENV, DEFAULT_TEST_NAMESPACE)


@pytest.fixture(scope="session")
def database_url() -> Iterator[str]:
    """One container per test session, named from TEST_NAMESPACE so parallel
    task suites never share state."""
    with PostgresContainer(
        POSTGRES_IMAGE,
        username="quant",
        password="quant",
        dbname=f"quant_test_{test_namespace()}",
        driver="psycopg",
    ) as container:
        url = container.get_connection_url()
        os.environ[DATABASE_URL_ENV] = url
        yield url


@pytest.fixture(scope="session")
def alembic_config(database_url: str) -> Config:
    config = Config(str(BACKEND_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_ROOT / "migrations"))
    config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))
    return config


@pytest.fixture(scope="session")
def migrated_engine(database_url: str, alembic_config: Config) -> Iterator[Engine]:
    engine = create_engine(database_url, future=True)
    with engine.begin() as connection:
        connection.execute(text("CREATE EXTENSION IF NOT EXISTS pgcrypto"))
    command.upgrade(alembic_config, "head")
    yield engine
    engine.dispose()


@pytest.fixture
def db_session(migrated_engine: Engine) -> Iterator[Session]:
    """A session whose outermost transaction is rolled back, so one test's rows
    never reach the next."""
    connection = migrated_engine.connect()
    transaction = connection.begin()
    session = Session(
        bind=connection, expire_on_commit=False, join_transaction_mode="create_savepoint"
    )
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture(scope="session")
def session_factory(migrated_engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=migrated_engine, expire_on_commit=False, future=True)


@pytest.fixture
def clean_indicator_configs(migrated_engine: Engine) -> Iterator[None]:
    """One test's saved indicator versions must not change another's version
    numbers, so the table is emptied per test and the registry reseeds from
    the definitions. The pins go first: the foreign key is RESTRICT, which is
    the invariant a delete test depends on.
    """
    _truncate_indicator_configs(migrated_engine)
    yield
    _truncate_indicator_configs(migrated_engine)


def _truncate_indicator_configs(engine: Engine) -> None:
    with engine.begin() as connection:
        connection.execute(text("DELETE FROM indicator_configs_strategy_versions"))
        connection.execute(text("DELETE FROM indicator_configs"))


@pytest.fixture
def active_indicator_config_ids(
    session_factory: sessionmaker[Session], clean_indicator_configs: None
) -> dict[str, int]:
    """Every registered indicator's active configuration id (S-25.2 G-1).

    The registry service materialises a configuration per indicator from its
    definition's defaults. A strategy config built by hand needs a real id to
    pin, because the version insert writes the pin row from it.
    """
    registries = build_registries(Settings(), session_factory)
    service = IndicatorRegistryService(
        registries.indicators,
        PostgresIndicatorConfigRepository(session_factory),
        ParameterResolver(lambda key: registries.indicators.get(key).parameters),
    )
    return service.active_configuration_ids()


@pytest.fixture(scope="session")
def exchange_adapter() -> NseExchangeAdapter:
    """The real adapter, constructed from an ExchangeSettings record rather
    than the environment, so a unit case needs no .env."""
    return NseExchangeAdapter(
        ExchangeSettings(
            calendar_source_symbol=CALENDAR_SOURCE_SYMBOL,
            benchmark_symbol=CALENDAR_SOURCE_SYMBOL,
            trading_days_per_year=TRADING_DAYS_PER_YEAR,
        )
    )


@pytest.fixture
def bar_repository(
    session_factory: sessionmaker[Session], exchange_adapter: NseExchangeAdapter
) -> PostgresDailyBarRepository:
    return PostgresDailyBarRepository(session_factory, exchange_adapter)


@pytest.fixture
def clean_market_data(migrated_engine: Engine) -> Iterator[None]:
    """Market-data rows are deleted before and after each case, so ingestion
    counts are the case's own and not a predecessor's."""
    _truncate_market_data(migrated_engine)
    yield
    _truncate_market_data(migrated_engine)


def _truncate_market_data(engine: Engine) -> None:
    """Strategies go first: every foreign key onto symbols that is not a
    CASCADE is a RESTRICT, so deleting a symbol while a strategy references it
    is rejected - which is the schema working, not a fixture problem. Deleting
    the strategies cascades to their versions, artifacts, runs and trades."""
    with engine.begin() as connection:
        connection.execute(text("DELETE FROM strategies"))
        connection.execute(text("DELETE FROM daily_bars"))
        connection.execute(text("DELETE FROM trading_days"))
        connection.execute(text("DELETE FROM symbols"))


@pytest.fixture
def seeded_symbol(
    migrated_engine: Engine, clean_market_data: None, exchange_adapter: NseExchangeAdapter
) -> int:
    with migrated_engine.begin() as connection:
        exchange_id = connection.execute(
            text("SELECT id FROM exchanges WHERE key = :key"), {"key": exchange_adapter.key}
        ).scalar_one()
        return int(
            connection.execute(
                text(
                    "INSERT INTO symbols (symbol, vendor_symbol, exchange_id, vendor_key) "
                    "VALUES (:symbol, :vendor_symbol, :exchange_id, :vendor_key) RETURNING id"
                ),
                {
                    "symbol": SEEDED_SYMBOL,
                    "vendor_symbol": SEEDED_VENDOR_SYMBOL,
                    "exchange_id": exchange_id,
                    "vendor_key": VENDOR_KEY_YFINANCE,
                },
            ).scalar_one()
        )
