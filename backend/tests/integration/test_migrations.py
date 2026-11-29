"""Migrations round-trip on a database that already holds rows, including
nulls in nullable columns (S-19.2, S-6.4 block)."""

from __future__ import annotations

from datetime import date

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, text

pytestmark = pytest.mark.integration

EXPECTED_HEAD = "0005_validation_period_and_search"
EXPECTED_TABLE_COUNT = 14


def _insert_rows_with_nulls(engine: Engine) -> None:
    with engine.begin() as connection:
        exchange_id = connection.execute(
            text("SELECT id FROM exchanges WHERE key = 'NSE'")
        ).scalar_one()
        symbol_id = connection.execute(
            text(
                "INSERT INTO symbols (symbol, vendor_symbol, exchange_id) "
                "VALUES ('ROUNDTRIP', 'ROUNDTRIP.NS', :exchange_id) RETURNING id"
            ),
            {"exchange_id": exchange_id},
        ).scalar_one()
        connection.execute(
            text(
                "INSERT INTO trading_days (exchange_id, trade_date, source_symbol) "
                "VALUES (:exchange_id, :trade_date, '^NSEI') ON CONFLICT DO NOTHING"
            ),
            {"exchange_id": exchange_id, "trade_date": date(2024, 2, 1)},
        )
        connection.execute(
            text(
                'INSERT INTO daily_bars (symbol_id, trade_date, "open", high, low, close, '
                "volume, exchange_id) VALUES (:symbol_id, :trade_date, 100, 110, 90, 105, "
                "1000, :exchange_id)"
            ),
            {"symbol_id": symbol_id, "trade_date": date(2024, 2, 1), "exchange_id": exchange_id},
        )
        # name, listed_on and the validation dates stay null on purpose: the
        # round-trip must survive nulls in nullable columns.
        connection.execute(
            text(
                "INSERT INTO strategies (name, kind, symbol_id) "
                "VALUES ('round-trip', 'manual', :symbol_id)"
            ),
            {"symbol_id": symbol_id},
        )


def test_upgrade_downgrade_upgrade_on_a_populated_database(
    migrated_engine: Engine, alembic_config: Config
) -> None:
    _insert_rows_with_nulls(migrated_engine)

    command.downgrade(alembic_config, "base")
    with migrated_engine.connect() as connection:
        remaining = connection.execute(
            text("SELECT count(*) FROM information_schema.tables WHERE table_schema = 'public'")
        ).scalar_one()
    assert remaining == 1, "only alembic_version survives a downgrade to base"

    command.upgrade(alembic_config, "head")
    with migrated_engine.connect() as connection:
        head = connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
        tables = connection.execute(
            text(
                "SELECT count(*) FROM information_schema.tables "
                "WHERE table_schema = 'public' AND table_name <> 'alembic_version'"
            )
        ).scalar_one()
        seeded = connection.execute(
            text("SELECT count(*) FROM exchanges WHERE key = 'NSE'")
        ).scalar_one()
    assert head == EXPECTED_HEAD
    assert tables == EXPECTED_TABLE_COUNT
    assert seeded == 1, "0001 seeds exactly one exchange row"


def test_updated_at_trigger_moves_on_update(migrated_engine: Engine) -> None:
    with migrated_engine.begin() as connection:
        before = connection.execute(
            text("SELECT updated_at FROM exchanges WHERE key = 'NSE'")
        ).scalar_one()
        connection.execute(text("UPDATE exchanges SET label = label || '.' WHERE key = 'NSE'"))
        after = connection.execute(
            text("SELECT updated_at FROM exchanges WHERE key = 'NSE'")
        ).scalar_one()
        connection.execute(text("UPDATE exchanges SET label = rtrim(label, '.') WHERE key = 'NSE'"))
    assert after > before, "set_updated_at() maintains updated_at, not the ORM"
