"""One rejection case per CHECK, UNIQUE, partial index and foreign key of the
indicator-configuration tables (S-25.2 G-1), plus the 0006 data migration's
round-trip on populated strategy versions.

The database is the unit under test, so no service stands between the
statement and the constraint: the service pre-checks are what produce a clean
409, and these cases prove the invariant survives even when nothing checks it
first.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from typing import Any

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, text
from sqlalchemy.exc import IntegrityError

from app.constants.indicators import (
    INDICATOR_KEY_SIMPLE_MOVING_AVERAGE_RATIO,
    PLOT_AXIS_OSCILLATOR,
)

pytestmark = pytest.mark.integration

INSERT_CONFIG = (
    "INSERT INTO indicator_configs (indicator_key, version_number, parameters, plot_axis, "
    "warmup_bars, is_active) VALUES (:indicator_key, :version_number, :parameters, "
    ":plot_axis, :warmup_bars, :is_active) RETURNING id"
)
INSERT_PIN = (
    "INSERT INTO indicator_configs_strategy_versions "
    "(indicator_config_id, strategy_version_id, column_name) "
    "VALUES (:indicator_config_id, :strategy_version_id, :column_name)"
)
CONSTRAINED_KEY = "constraint_probe"
PROBE_SYMBOL = "PROBECO"
PROBE_STRATEGY_NAME = "constraint-probe"
MIGRATE_SYMBOL = "MIGRATECO"
MIGRATE_STRATEGY_NAME = "migrate-probe"
COLUMN_NAME = "probe_column"
PARAMETERS = '{"window": 20}'
WARMUP_BARS = 20
UNKNOWN_AXIS = "left"
NEGATIVE_WARMUP = -1
ZERO_VERSION = 0
SCHEMA_VERSION_WITH_INLINE_CHOICES = 1
SCHEMA_VERSION_WITH_CONFIG_IDS = 2
REVISION_BEFORE = "0005_validation_period_and_search"
SHARED_WINDOW = 15


def _drop_probe_rows(
    engine: Engine, indicator_key: str | None, strategy_name: str, symbol: str
) -> None:
    """Strategies first, then configurations, then symbols: the pin foreign key
    to indicator_configs is RESTRICT and the symbol foreign key on strategies
    is too, so only the strategy can go first - its versions and their pins
    follow it by CASCADE, which then frees the configuration."""
    with engine.begin() as connection:
        connection.execute(
            text("DELETE FROM strategies WHERE name = :name"), {"name": strategy_name}
        )
        if indicator_key is not None:
            connection.execute(
                text("DELETE FROM indicator_configs WHERE indicator_key = :key"),
                {"key": indicator_key},
            )
        connection.execute(text("DELETE FROM symbols WHERE symbol = :symbol"), {"symbol": symbol})


def _insert_config(connection: Any, **overrides: Any) -> int:
    values: dict[str, Any] = {
        "indicator_key": CONSTRAINED_KEY,
        "version_number": 1,
        "parameters": PARAMETERS,
        "plot_axis": PLOT_AXIS_OSCILLATOR,
        "warmup_bars": WARMUP_BARS,
        "is_active": False,
    }
    values.update(overrides)
    return int(connection.execute(text(INSERT_CONFIG), values).scalar_one())


@pytest.fixture
def probe_rows(migrated_engine: Engine) -> Iterator[dict[str, int]]:
    """A retired configuration and a strategy version to pin it to. Removed
    afterwards so the registry's own version numbers are untouched, and before
    as well, so a test that fails mid-way does not take the rest of the file
    with it."""
    _drop_probe_rows(migrated_engine, CONSTRAINED_KEY, PROBE_STRATEGY_NAME, PROBE_SYMBOL)
    with migrated_engine.begin() as connection:
        exchange_id = connection.execute(
            text("SELECT id FROM exchanges WHERE key = 'NSE'")
        ).scalar_one()
        symbol_id = connection.execute(
            text(
                "INSERT INTO symbols (symbol, vendor_symbol, exchange_id) "
                "VALUES (:symbol, :vendor_symbol, :exchange_id) RETURNING id"
            ),
            {
                "symbol": PROBE_SYMBOL,
                "vendor_symbol": f"{PROBE_SYMBOL}.NS",
                "exchange_id": exchange_id,
            },
        ).scalar_one()
        strategy_id = connection.execute(
            text(
                "INSERT INTO strategies (name, kind, symbol_id) "
                "VALUES (:name, 'manual', :symbol_id) RETURNING id"
            ),
            {"name": PROBE_STRATEGY_NAME, "symbol_id": symbol_id},
        ).scalar_one()
        version_id = connection.execute(
            text(
                "INSERT INTO strategy_versions (strategy_id, version_number, config, "
                "resolved_parameters, seed) VALUES (:strategy_id, 1, '{}', '{}', 7) RETURNING id"
            ),
            {"strategy_id": strategy_id},
        ).scalar_one()
        config_id = _insert_config(connection)
    yield {"config_id": config_id, "strategy_version_id": version_id, "symbol_id": symbol_id}
    _drop_probe_rows(migrated_engine, CONSTRAINED_KEY, PROBE_STRATEGY_NAME, PROBE_SYMBOL)


def test_two_versions_of_one_indicator_cannot_share_a_number(
    migrated_engine: Engine, probe_rows: dict[str, int]
) -> None:
    with pytest.raises(IntegrityError), migrated_engine.begin() as connection:
        _insert_config(connection, version_number=1)


def test_a_version_number_below_one_is_rejected(
    migrated_engine: Engine, probe_rows: dict[str, int]
) -> None:
    with pytest.raises(IntegrityError), migrated_engine.begin() as connection:
        _insert_config(connection, version_number=ZERO_VERSION)


def test_a_negative_warmup_is_rejected(migrated_engine: Engine, probe_rows: dict[str, int]) -> None:
    with pytest.raises(IntegrityError), migrated_engine.begin() as connection:
        _insert_config(connection, version_number=2, warmup_bars=NEGATIVE_WARMUP)


def test_an_unknown_plot_axis_is_rejected(
    migrated_engine: Engine, probe_rows: dict[str, int]
) -> None:
    with pytest.raises(IntegrityError), migrated_engine.begin() as connection:
        _insert_config(connection, version_number=2, plot_axis=UNKNOWN_AXIS)


def test_one_indicator_cannot_have_two_active_configurations(
    migrated_engine: Engine, probe_rows: dict[str, int]
) -> None:
    """The partial unique index, not a service convention, is what makes
    "exactly one configuration is in force" true."""
    with migrated_engine.begin() as connection:
        _insert_config(connection, version_number=2, is_active=True)
    with pytest.raises(IntegrityError), migrated_engine.begin() as connection:
        _insert_config(connection, version_number=3, is_active=True)


def test_a_pin_to_a_missing_configuration_is_rejected(
    migrated_engine: Engine, probe_rows: dict[str, int]
) -> None:
    with pytest.raises(IntegrityError), migrated_engine.begin() as connection:
        connection.execute(
            text(INSERT_PIN),
            {
                "indicator_config_id": probe_rows["config_id"] + 1_000_000,
                "strategy_version_id": probe_rows["strategy_version_id"],
                "column_name": COLUMN_NAME,
            },
        )


def test_a_pin_to_a_missing_strategy_version_is_rejected(
    migrated_engine: Engine, probe_rows: dict[str, int]
) -> None:
    with pytest.raises(IntegrityError), migrated_engine.begin() as connection:
        connection.execute(
            text(INSERT_PIN),
            {
                "indicator_config_id": probe_rows["config_id"],
                "strategy_version_id": probe_rows["strategy_version_id"] + 1_000_000,
                "column_name": COLUMN_NAME,
            },
        )


def test_the_same_pin_cannot_be_written_twice(
    migrated_engine: Engine, probe_rows: dict[str, int]
) -> None:
    pin = {
        "indicator_config_id": probe_rows["config_id"],
        "strategy_version_id": probe_rows["strategy_version_id"],
        "column_name": COLUMN_NAME,
    }
    with migrated_engine.begin() as connection:
        connection.execute(text(INSERT_PIN), pin)
    with pytest.raises(IntegrityError), migrated_engine.begin() as connection:
        connection.execute(text(INSERT_PIN), pin)


def test_a_pinned_configuration_cannot_be_deleted(
    migrated_engine: Engine, probe_rows: dict[str, int]
) -> None:
    """RESTRICT is the backstop behind the repository's pin count: a race that
    slips past the pre-check still cannot orphan a strategy version."""
    with migrated_engine.begin() as connection:
        connection.execute(
            text(INSERT_PIN),
            {
                "indicator_config_id": probe_rows["config_id"],
                "strategy_version_id": probe_rows["strategy_version_id"],
                "column_name": COLUMN_NAME,
            },
        )
    with pytest.raises(IntegrityError), migrated_engine.begin() as connection:
        connection.execute(
            text("DELETE FROM indicator_configs WHERE id = :id"),
            {"id": probe_rows["config_id"]},
        )


def test_deleting_a_strategy_version_takes_its_pins_with_it(
    migrated_engine: Engine, probe_rows: dict[str, int]
) -> None:
    with migrated_engine.begin() as connection:
        connection.execute(
            text(INSERT_PIN),
            {
                "indicator_config_id": probe_rows["config_id"],
                "strategy_version_id": probe_rows["strategy_version_id"],
                "column_name": COLUMN_NAME,
            },
        )
        connection.execute(
            text("DELETE FROM strategy_versions WHERE id = :id"),
            {"id": probe_rows["strategy_version_id"]},
        )
        remaining = connection.execute(
            text(
                "SELECT count(*) FROM indicator_configs_strategy_versions "
                "WHERE indicator_config_id = :id"
            ),
            {"id": probe_rows["config_id"]},
        ).scalar_one()
    assert remaining == 0, "the pin FK to strategy_versions cascades"


def _inline_choice_version(
    connection: Any, strategy_id: int, version_number: int, indicators: list[dict[str, Any]]
) -> int:
    """A schema-version-1 strategy version: the parameters live inside the
    config entry and the resolved document repeats them, which is the shape
    0006 has to lift out."""
    resolved = {
        indicator["indicator_key"]: {
            name: {"value": choice["value"], "provenance": "manual"}
            for name, choice in indicator["parameter_choices"].items()
        }
        for indicator in indicators
    }
    return int(
        connection.execute(
            text(
                "INSERT INTO strategy_versions (strategy_id, version_number, "
                "config_schema_version, config, resolved_parameters, seed) "
                "VALUES (:strategy_id, :version_number, :schema_version, :config, "
                ":resolved, 7) RETURNING id"
            ),
            {
                "strategy_id": strategy_id,
                "version_number": version_number,
                "schema_version": SCHEMA_VERSION_WITH_INLINE_CHOICES,
                "config": json.dumps({"indicators": indicators}),
                "resolved": json.dumps(resolved),
            },
        ).scalar_one()
    )


@pytest.fixture
def versions_before_0006(migrated_engine: Engine, alembic_config: Config) -> Iterator[list[int]]:
    """Three schema-1 versions on the revision before 0006: one naming no
    indicator, and two sharing one parameter set so the dedup is exercised."""
    command.downgrade(alembic_config, REVISION_BEFORE)
    _drop_probe_rows(migrated_engine, None, MIGRATE_STRATEGY_NAME, MIGRATE_SYMBOL)
    with migrated_engine.begin() as connection:
        exchange_id = connection.execute(
            text("SELECT id FROM exchanges WHERE key = 'NSE'")
        ).scalar_one()
        symbol_id = connection.execute(
            text(
                "INSERT INTO symbols (symbol, vendor_symbol, exchange_id) "
                "VALUES (:symbol, :vendor_symbol, :exchange_id) RETURNING id"
            ),
            {
                "symbol": MIGRATE_SYMBOL,
                "vendor_symbol": f"{MIGRATE_SYMBOL}.NS",
                "exchange_id": exchange_id,
            },
        ).scalar_one()
        strategy_id = connection.execute(
            text(
                "INSERT INTO strategies (name, kind, symbol_id) "
                "VALUES (:name, 'manual', :symbol_id) RETURNING id"
            ),
            {"name": MIGRATE_STRATEGY_NAME, "symbol_id": symbol_id},
        ).scalar_one()
        shared = [
            {
                "indicator_key": INDICATOR_KEY_SIMPLE_MOVING_AVERAGE_RATIO,
                "column_name": "sma",
                "parameter_choices": {"window": {"mode": "manual", "value": SHARED_WINDOW}},
            }
        ]
        bare = int(
            connection.execute(
                text(
                    "INSERT INTO strategy_versions (strategy_id, version_number, "
                    "config_schema_version, config, resolved_parameters, seed) "
                    "VALUES (:strategy_id, 1, 1, '{}', '{}', 7) RETURNING id"
                ),
                {"strategy_id": strategy_id},
            ).scalar_one()
        )
        first = _inline_choice_version(connection, strategy_id, 2, shared)
        second = _inline_choice_version(connection, strategy_id, 3, shared)
    yield [bare, first, second]
    command.downgrade(alembic_config, REVISION_BEFORE)
    _drop_probe_rows(migrated_engine, None, MIGRATE_STRATEGY_NAME, MIGRATE_SYMBOL)
    command.upgrade(alembic_config, "head")


def test_0006_lifts_shared_parameters_into_one_configuration(
    migrated_engine: Engine, alembic_config: Config, versions_before_0006: list[int]
) -> None:
    bare, first, second = versions_before_0006

    command.upgrade(alembic_config, "head")

    with migrated_engine.connect() as connection:
        rows = connection.execute(
            text(
                "SELECT id, config, config_schema_version FROM strategy_versions "
                "WHERE id = ANY(:ids) ORDER BY id"
            ),
            {"ids": versions_before_0006},
        ).all()
        configs = connection.execute(
            text(
                "SELECT count(*) FROM indicator_configs WHERE indicator_key = :key "
                "AND parameters = :parameters"
            ),
            {
                "key": INDICATOR_KEY_SIMPLE_MOVING_AVERAGE_RATIO,
                "parameters": f'{{"window": {SHARED_WINDOW}}}',
            },
        ).scalar_one()
        pins = connection.execute(
            text(
                "SELECT count(*) FROM indicator_configs_strategy_versions "
                "WHERE strategy_version_id = ANY(:ids)"
            ),
            {"ids": versions_before_0006},
        ).scalar_one()
    by_id = {row.id: row for row in rows}

    assert configs == 1, "one parameter set is one configuration, however many versions use it"
    assert pins == 2, "both versions that name the indicator are pinned"
    assert (
        by_id[first].config["indicators"][0]["indicator_config_id"]
        == (by_id[second].config["indicators"][0]["indicator_config_id"])
    )
    assert "parameter_choices" not in by_id[first].config["indicators"][0]
    assert [row.config_schema_version for row in rows] == [SCHEMA_VERSION_WITH_CONFIG_IDS] * 3, (
        "a config naming no indicator still moves to schema version 2"
    )
    assert by_id[bare].config == {}


def test_0006_downgrade_restores_inline_choices(
    migrated_engine: Engine, alembic_config: Config, versions_before_0006: list[int]
) -> None:
    bare, first, _ = versions_before_0006
    command.upgrade(alembic_config, "head")

    command.downgrade(alembic_config, REVISION_BEFORE)

    with migrated_engine.connect() as connection:
        rows = connection.execute(
            text(
                "SELECT id, config, config_schema_version FROM strategy_versions "
                "WHERE id = ANY(:ids) ORDER BY id"
            ),
            {"ids": versions_before_0006},
        ).all()
    by_id = {row.id: row for row in rows}

    assert by_id[first].config["indicators"][0]["parameter_choices"] == {
        "window": {"mode": "manual", "value": SHARED_WINDOW}
    }
    assert "indicator_config_id" not in by_id[first].config["indicators"][0]
    assert [row.config_schema_version for row in rows] == [
        SCHEMA_VERSION_WITH_INLINE_CHOICES
    ] * 3, "every row returns to schema version 1, indicators or not"
    assert by_id[bare].config == {}
