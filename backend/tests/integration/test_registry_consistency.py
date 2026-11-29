"""The registry-consistency guard check of S-15.4 against a real Postgres.

Both directions matter: a database of consistent rows must pass, so the check
is not a permanent alarm, and a row carrying a key no registry resolves must be
reported with the location that holds it, so the owner can find the row. The
unregistered keys are inserted directly because no service would write one - a
plugin key is validated by its registry before any insert, and
S-24.0 deliberately gives it no database `CHECK`.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.config.settings import Settings
from app.constants.errors import ERR_REGISTRY_INCONSISTENT
from app.constants.jobs import JOB_TYPE_BACKTEST
from app.constants.market import VENDOR_KEY_YFINANCE
from app.dependencies import build_dependencies
from app.exceptions.registry_inconsistent_error import RegistryInconsistentError
from app.models.api.plugin_key_location import PluginKeyLocation
from app.repositories.postgres_plugin_key_repository import PostgresPluginKeyRepository
from app.services.registry_consistency_checker import (
    UNREGISTERED_KEYS_DETAIL,
    RegistryConsistencyChecker,
)

pytestmark = pytest.mark.integration

UNREGISTERED_VENDOR_KEY = "mystery_vendor"
UNREGISTERED_JOB_TYPE = "mystery_job"
EXTRA_SYMBOL = "GHOSTCO"
EXTRA_VENDOR_SYMBOL = "GHOSTCO.NS"
EMPTY_PAYLOAD = "{}"


@pytest.fixture
def checker(
    session_factory: sessionmaker[Session], tmp_path: Path, seeded_symbol: int
) -> RegistryConsistencyChecker:
    dependencies = build_dependencies(Settings(model_artifact_dir=tmp_path), session_factory)
    return RegistryConsistencyChecker(
        PostgresPluginKeyRepository(session_factory), dependencies.registries
    )


@pytest.fixture
def queued_job(migrated_engine: Engine) -> Iterator[None]:
    """One job of a registered type, so the consistent case reads a real row in
    every table the check covers and not only in `symbols`."""
    _insert_job(migrated_engine, JOB_TYPE_BACKTEST)
    yield
    _delete_jobs(migrated_engine)


def _insert_job(engine: Engine, job_type: str) -> None:
    with engine.begin() as connection:
        connection.execute(
            text("INSERT INTO jobs (job_type, payload) VALUES (:job_type, :payload)"),
            {"job_type": job_type, "payload": EMPTY_PAYLOAD},
        )


def _delete_jobs(engine: Engine) -> None:
    with engine.begin() as connection:
        connection.execute(text("DELETE FROM jobs"))


def _insert_symbol(engine: Engine, vendor_key: str) -> None:
    with engine.begin() as connection:
        exchange_id = connection.execute(text("SELECT id FROM exchanges LIMIT 1")).scalar_one()
        connection.execute(
            text(
                "INSERT INTO symbols (symbol, vendor_symbol, exchange_id, vendor_key) "
                "VALUES (:symbol, :vendor_symbol, :exchange_id, :vendor_key)"
            ),
            {
                "symbol": EXTRA_SYMBOL,
                "vendor_symbol": EXTRA_VENDOR_SYMBOL,
                "exchange_id": exchange_id,
                "vendor_key": vendor_key,
            },
        )


def test_a_database_of_consistent_rows_reports_nothing(
    checker: RegistryConsistencyChecker, queued_job: None
) -> None:
    assert checker.find_unregistered_keys() == ()
    checker.assert_consistent()


def test_a_symbol_with_an_unregistered_vendor_reports_its_location(
    checker: RegistryConsistencyChecker, migrated_engine: Engine
) -> None:
    _insert_symbol(migrated_engine, UNREGISTERED_VENDOR_KEY)

    findings = checker.find_unregistered_keys()

    assert [(finding.location, finding.key) for finding in findings] == [
        (PluginKeyLocation.SYMBOL_VENDOR_KEY, UNREGISTERED_VENDOR_KEY)
    ]


def test_a_registered_vendor_on_a_second_symbol_is_not_reported(
    checker: RegistryConsistencyChecker, migrated_engine: Engine
) -> None:
    _insert_symbol(migrated_engine, VENDOR_KEY_YFINANCE)

    assert checker.find_unregistered_keys() == ()


def test_an_unregistered_job_type_is_reported_and_raises_with_every_offender(
    checker: RegistryConsistencyChecker, migrated_engine: Engine
) -> None:
    _insert_symbol(migrated_engine, UNREGISTERED_VENDOR_KEY)
    _insert_job(migrated_engine, UNREGISTERED_JOB_TYPE)
    try:
        with pytest.raises(RegistryInconsistentError) as raised:
            checker.assert_consistent()
    finally:
        _delete_jobs(migrated_engine)

    assert raised.value.error_code == ERR_REGISTRY_INCONSISTENT
    offenders = raised.value.details[UNREGISTERED_KEYS_DETAIL]
    assert {(offender["location"], offender["key"]) for offender in offenders} == {
        (PluginKeyLocation.SYMBOL_VENDOR_KEY, UNREGISTERED_VENDOR_KEY),
        (PluginKeyLocation.JOB_TYPE, UNREGISTERED_JOB_TYPE),
    }
