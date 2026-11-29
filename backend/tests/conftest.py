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
from sqlalchemy.orm import Session
from testcontainers.postgres import PostgresContainer

BACKEND_ROOT = Path(__file__).resolve().parent.parent
POSTGRES_IMAGE = "postgres:16-alpine"
DATABASE_URL_ENV = "QP_DATABASE_URL"
TEST_NAMESPACE_ENV = "TEST_NAMESPACE"
DEFAULT_TEST_NAMESPACE = "local"
SQLALCHEMY_DRIVER = "postgresql+psycopg"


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
