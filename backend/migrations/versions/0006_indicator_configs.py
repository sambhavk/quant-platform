"""stored indicator configurations and the strategy versions pinned to them

Revision ID: 0006_indicator_configs
Revises: 0005_validation_period_and_search

S-25.2 G-1. Before this revision an indicator's parameters lived inside every
strategy config that used it, so "what is this indicator set to" had as many
answers as there were strategies. After it, a configuration is a row with a
version number and an active flag, and a strategy version names one by id.

The data migration is not optional: it lifts each distinct parameter set a
version already resolved into its own configuration row, rewrites the config
documents to name it, and records the pin. Two config shapes alive at once
would double every code path that reads a strategy's indicators, so there is
exactly one after this runs (decision D-C).

The registry is imported to compute a migrated row's warmup and to seed its
axis and prose. That is heavier coupling than a migration usually carries, but
the alternative is writing a wrong warmup into a column the plot preflight
reads, and the values a definition declares are the only correct source. A
stored key the registry no longer knows aborts the upgrade on purpose: its
parameters cannot be migrated faithfully, and dropping the indicator would
silently change what that strategy version means.

The axis vocabulary is frozen here as literals rather than read from
app.constants.indicators. A revision's DDL is a historical fact; reading a
live constant would make this CHECK say something different next year without
a new revision.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from typing import Any

import sqlalchemy as sa
from alembic import op

from app.constants.strategies import (
    CONFIG_FIELD_COLUMN_NAME,
    CONFIG_FIELD_INDICATOR_CONFIG_ID,
    CONFIG_FIELD_INDICATORS,
)
from app.domain.indicators.builtin_indicators import register_builtin_indicators
from app.domain.indicators.indicator_registry import IndicatorRegistry

revision: str = "0006_indicator_configs"
down_revision: str | None = "0005_validation_period_and_search"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PLUGIN_KEY_LENGTH = 64
COLUMN_NAME_LENGTH = 128
SCHEMA_VERSION_WITH_CONFIG_IDS = 2
SCHEMA_VERSION_WITH_INLINE_CHOICES = 1
FIRST_VERSION_NUMBER = 1
PARAMETER_CHOICES_FIELD = "parameter_choices"
INDICATOR_KEY_FIELD = "indicator_key"
VALUE_FIELD = "value"
PARAMETER_MODE_MANUAL = "manual"
MODE_FIELD = "mode"

TRIGGER = """
CREATE TRIGGER indicator_configs_set_updated_at
BEFORE UPDATE ON indicator_configs
FOR EACH ROW EXECUTE FUNCTION set_updated_at();
"""
# Frozen copy of PLOT_AXES as it stood at this revision (see the module
# docstring); a later change to that constant needs its own revision.
AXES_AT_THIS_REVISION = ("price", "oscillator")
ALLOWED_AXES = ", ".join(f"'{axis}'" for axis in AXES_AT_THIS_REVISION)


def upgrade() -> None:
    _create_tables()
    _migrate_strategy_configs()


def downgrade() -> None:
    _restore_inline_choices()
    op.drop_table("indicator_configs_strategy_versions")
    op.execute("DROP TRIGGER IF EXISTS indicator_configs_set_updated_at ON indicator_configs")
    op.drop_table("indicator_configs")


def _create_tables() -> None:
    op.create_table(
        "indicator_configs",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("indicator_key", sa.String(PLUGIN_KEY_LENGTH), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("parameters", sa.dialects.postgresql.JSONB(), nullable=False),
        sa.Column("plot_axis", sa.String(PLUGIN_KEY_LENGTH), nullable=False),
        sa.Column("warmup_bars", sa.Integer(), nullable=False),
        sa.Column("reading_note", sa.Text(), nullable=True),
        sa.Column("caveat_note", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.UniqueConstraint(
            "indicator_key",
            "version_number",
            name="indicator_configs_indicator_key_version_number_key",
        ),
        sa.CheckConstraint(
            "version_number >= 1", name="indicator_configs_version_number_positive_check"
        ),
        sa.CheckConstraint(
            "warmup_bars >= 0", name="indicator_configs_warmup_bars_not_negative_check"
        ),
        sa.CheckConstraint(
            f"plot_axis IN ({ALLOWED_AXES})", name="indicator_configs_plot_axis_known_check"
        ),
    )
    # One active configuration per indicator, as a database invariant rather
    # than a service convention.
    op.create_index(
        "indicator_configs_active_idx",
        "indicator_configs",
        ["indicator_key"],
        unique=True,
        postgresql_where=sa.text("is_active"),
    )
    op.execute(TRIGGER)

    op.create_table(
        "indicator_configs_strategy_versions",
        sa.Column("indicator_config_id", sa.BigInteger(), nullable=False),
        sa.Column("strategy_version_id", sa.BigInteger(), nullable=False),
        sa.Column("column_name", sa.String(COLUMN_NAME_LENGTH), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.ForeignKeyConstraint(
            ["indicator_config_id"],
            ["indicator_configs.id"],
            name="indicator_configs_strategy_versions_indicator_config_id_fkey",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["strategy_version_id"],
            ["strategy_versions.id"],
            name="indicator_configs_strategy_versions_strategy_version_id_fkey",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "indicator_config_id",
            "strategy_version_id",
            "column_name",
            name="indicator_configs_strategy_versions_pkey",
        ),
    )
    op.create_index(
        "indicator_configs_strategy_versions_strategy_version_id_idx",
        "indicator_configs_strategy_versions",
        ["strategy_version_id"],
    )


def _registry() -> IndicatorRegistry:
    registry = IndicatorRegistry()
    register_builtin_indicators(registry)
    return registry


def _migrate_strategy_configs() -> None:
    """Oldest version first, so a configuration's version number follows the
    order the parameters were first used in, and the configuration left active
    per indicator is the one the most recently saved version used. Ordered by
    id, not by (strategy_id, version_number): the latter walks strategy by
    strategy, which would leave the last strategy's parameters in force rather
    than the newest save's."""
    connection = op.get_bind()
    registry = _registry()
    rows = connection.execute(
        sa.text("SELECT id, config, resolved_parameters FROM strategy_versions ORDER BY id")
    ).all()
    config_ids: dict[tuple[str, str], int] = {}
    newest_by_indicator: dict[str, int] = {}
    for version_id, config, resolved_parameters in rows:
        indicators = list(config.get(CONFIG_FIELD_INDICATORS, ()))
        rewritten = []
        for entry in indicators:
            indicator_key = entry[INDICATOR_KEY_FIELD]
            parameters = _resolved_values(resolved_parameters, indicator_key, registry)
            config_id = _config_id(connection, registry, config_ids, indicator_key, parameters)
            newest_by_indicator[indicator_key] = config_id
            rewritten.append(
                {
                    INDICATOR_KEY_FIELD: indicator_key,
                    CONFIG_FIELD_COLUMN_NAME: entry[CONFIG_FIELD_COLUMN_NAME],
                    CONFIG_FIELD_INDICATOR_CONFIG_ID: config_id,
                }
            )
            connection.execute(
                sa.text(
                    "INSERT INTO indicator_configs_strategy_versions "
                    "(indicator_config_id, strategy_version_id, column_name) "
                    "VALUES (:config_id, :version_id, :column_name) "
                    "ON CONFLICT DO NOTHING"
                ),
                {
                    "config_id": config_id,
                    "version_id": version_id,
                    "column_name": entry[CONFIG_FIELD_COLUMN_NAME],
                },
            )
        # A kind whose config names no indicators has nothing to rewrite, but
        # it still moves to schema version 2: leaving it at 1 would mean two
        # live schema versions for one config shape, which is what decision
        # D-C exists to prevent.
        _set_config(
            connection,
            version_id,
            {**config, CONFIG_FIELD_INDICATORS: rewritten} if indicators else config,
            SCHEMA_VERSION_WITH_CONFIG_IDS,
        )
    # The configuration the newest version used is the one in force. An
    # indicator no strategy has used gets no row here; the registry service
    # seeds it from the definition's defaults on first read.
    for config_id in newest_by_indicator.values():
        connection.execute(
            sa.text("UPDATE indicator_configs SET is_active = true WHERE id = :config_id"),
            {"config_id": config_id},
        )


def _resolved_values(
    resolved_parameters: dict[str, Any], indicator_key: str, registry: IndicatorRegistry
) -> dict[str, Any]:
    """What the version actually ran with. A parameter the document does not
    carry falls back to the definition's default, which is what the resolver
    would have written."""
    stored = resolved_parameters.get(indicator_key, {})
    values = {
        name: entry[VALUE_FIELD] if isinstance(entry, dict) else entry
        for name, entry in stored.items()
    }
    definition = registry.get(indicator_key)
    return {spec.name: values.get(spec.name, spec.default) for spec in definition.parameters}


def _fingerprint(parameters: dict[str, Any]) -> str:
    """Two parameter sets are the same configuration when their values are
    equal as numbers. Without the float coercion a window stored as 20 and one
    stored as 20.0 would fingerprint differently and produce two rows for one
    configuration; bools are excluded because they are not numbers here."""
    canonical = {
        name: float(value)
        if isinstance(value, int | float) and not isinstance(value, bool)
        else value
        for name, value in parameters.items()
    }
    return json.dumps(canonical, sort_keys=True)


def _config_id(
    connection: Any,
    registry: IndicatorRegistry,
    config_ids: dict[tuple[str, str], int],
    indicator_key: str,
    parameters: dict[str, Any],
) -> int:
    fingerprint = (indicator_key, _fingerprint(parameters))
    existing = config_ids.get(fingerprint)
    if existing is not None:
        return existing
    definition = registry.get(indicator_key)
    next_number = (
        connection.execute(
            sa.text(
                "SELECT COALESCE(MAX(version_number), 0) FROM indicator_configs "
                "WHERE indicator_key = :indicator_key"
            ),
            {"indicator_key": indicator_key},
        ).scalar_one()
        + FIRST_VERSION_NUMBER
    )
    config_id = connection.execute(
        sa.text(
            "INSERT INTO indicator_configs (indicator_key, version_number, parameters, "
            "plot_axis, warmup_bars, reading_note, caveat_note, is_active) "
            "VALUES (:indicator_key, :version_number, :parameters, :plot_axis, "
            ":warmup_bars, :reading_note, :caveat_note, false) RETURNING id"
        ),
        {
            "indicator_key": indicator_key,
            "version_number": next_number,
            "parameters": json.dumps(parameters),
            "plot_axis": definition.default_plot_axis,
            "warmup_bars": definition.warmup_bars(parameters),
            "reading_note": definition.default_reading_note or None,
            "caveat_note": definition.default_caveat_note or None,
        },
    ).scalar_one()
    config_ids[fingerprint] = config_id
    return config_id


def _restore_inline_choices() -> None:
    """Puts each pinned configuration's parameters back inside the config
    entry as manual choices, which is the shape schema version 1 reads."""
    connection = op.get_bind()
    rows = connection.execute(
        sa.text(
            "SELECT id, config FROM strategy_versions WHERE config_schema_version = :schema_version"
        ),
        {"schema_version": SCHEMA_VERSION_WITH_CONFIG_IDS},
    ).all()
    for version_id, config in rows:
        indicators = list(config.get(CONFIG_FIELD_INDICATORS, ()))
        rewritten = []
        for entry in indicators:
            parameters = connection.execute(
                sa.text("SELECT parameters FROM indicator_configs WHERE id = :config_id"),
                {"config_id": entry[CONFIG_FIELD_INDICATOR_CONFIG_ID]},
            ).scalar_one()
            rewritten.append(
                {
                    INDICATOR_KEY_FIELD: entry[INDICATOR_KEY_FIELD],
                    CONFIG_FIELD_COLUMN_NAME: entry[CONFIG_FIELD_COLUMN_NAME],
                    PARAMETER_CHOICES_FIELD: {
                        name: {MODE_FIELD: PARAMETER_MODE_MANUAL, VALUE_FIELD: value}
                        for name, value in parameters.items()
                    },
                }
            )
        # Mirrors the upgrade: a config with no indicators is returned to
        # schema version 1 without being rewritten, so a downgrade leaves no
        # row claiming a schema version this revision removed.
        _set_config(
            connection,
            version_id,
            {**config, CONFIG_FIELD_INDICATORS: rewritten} if indicators else config,
            SCHEMA_VERSION_WITH_INLINE_CHOICES,
        )


def _set_config(
    connection: Any, version_id: int, config: dict[str, Any], schema_version: int
) -> None:
    connection.execute(
        sa.text(
            "UPDATE strategy_versions SET config = :config, "
            "config_schema_version = :schema_version WHERE id = :version_id"
        ),
        {
            "config": json.dumps(config),
            "schema_version": schema_version,
            "version_id": version_id,
        },
    )
