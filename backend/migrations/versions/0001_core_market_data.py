"""core market data: exchanges, symbols, trading days, daily bars, sync runs

Revision ID: 0001_core_market_data
Revises: None
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from app.constants.exchanges.nse import (
    NSE_CURRENCY_CODE,
    NSE_KEY,
    NSE_LABEL,
    NSE_TIMEZONE_NAME,
)
from app.constants.market import INSTRUMENT_KIND_EQUITY, VENDOR_KEY_YFINANCE

revision: str = "0001_core_market_data"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

NSE_TRADING_DAYS_PER_YEAR = 252

SET_UPDATED_AT_FUNCTION = """
CREATE OR REPLACE FUNCTION set_updated_at() RETURNS trigger AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
"""

TRIGGER_TEMPLATE = """
CREATE TRIGGER {table}_set_updated_at
BEFORE UPDATE ON {table}
FOR EACH ROW EXECUTE FUNCTION set_updated_at();
"""

TRIGGERED_TABLES = ("exchanges", "symbols", "daily_bars", "data_sync_runs")


VERSION_COLUMN_WIDENING = (
    "ALTER TABLE alembic_version ALTER COLUMN version_num TYPE varchar(128)"
)


def upgrade() -> None:
    # Alembic's own version column is varchar(32) by default, which is shorter
    # than this project's revision names (0005_validation_period_and_search is
    # 33 characters). Widening it here, in the first revision, keeps the
    # revision names of S-7.11 and fails nothing later.
    op.execute(VERSION_COLUMN_WIDENING)
    op.execute(SET_UPDATED_AT_FUNCTION)

    op.create_table(
        "exchanges",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("key", sa.Text(), nullable=False),
        sa.Column("label", sa.Text(), nullable=False),
        sa.Column("currency_code", sa.String(length=3), nullable=False),
        sa.Column("timezone_name", sa.Text(), nullable=False),
        sa.Column("trading_days_per_year", sa.Integer(), nullable=False),
        sa.Column("is_enabled", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("key = upper(key)", name="exchanges_key_upper_check"),
        sa.CheckConstraint(
            "trading_days_per_year BETWEEN 200 AND 366",
            name="exchanges_trading_days_per_year_range_check",
        ),
        sa.PrimaryKeyConstraint("id", name="exchanges_pkey"),
        sa.UniqueConstraint("key", name="exchanges_key_key"),
    )

    op.create_table(
        "symbols",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("symbol", sa.Text(), nullable=False),
        sa.Column("vendor_symbol", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=True),
        sa.Column("exchange_id", sa.BigInteger(), nullable=False),
        sa.Column("vendor_key", sa.Text(), server_default=VENDOR_KEY_YFINANCE, nullable=False),
        sa.Column(
            "instrument_kind", sa.Text(), server_default=INSTRUMENT_KIND_EQUITY, nullable=False
        ),
        sa.Column("listed_on", sa.Date(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("symbol = upper(symbol)", name="symbols_symbol_upper_check"),
        sa.CheckConstraint(
            "instrument_kind IN ('equity', 'index')", name="symbols_instrument_kind_check"
        ),
        sa.ForeignKeyConstraint(
            ["exchange_id"], ["exchanges.id"], name="symbols_exchange_id_fkey", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name="symbols_pkey"),
        sa.UniqueConstraint("exchange_id", "symbol", name="symbols_exchange_id_symbol_key"),
        sa.UniqueConstraint(
            "vendor_key", "vendor_symbol", name="symbols_vendor_key_vendor_symbol_key"
        ),
    )
    op.create_index(
        "symbols_exchange_active_idx",
        "symbols",
        ["exchange_id", "is_active"],
        postgresql_where=sa.text("is_active"),
    )

    op.create_table(
        "trading_days",
        sa.Column("exchange_id", sa.BigInteger(), nullable=False),
        sa.Column("trade_date", sa.Date(), nullable=False),
        sa.Column("source_symbol", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["exchange_id"],
            ["exchanges.id"],
            name="trading_days_exchange_id_fkey",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("exchange_id", "trade_date", name="trading_days_pkey"),
    )

    op.create_table(
        "daily_bars",
        sa.Column("symbol_id", sa.BigInteger(), nullable=False),
        sa.Column("trade_date", sa.Date(), nullable=False),
        sa.Column("open", sa.Numeric(precision=18, scale=6), nullable=False),
        sa.Column("high", sa.Numeric(precision=18, scale=6), nullable=False),
        sa.Column("low", sa.Numeric(precision=18, scale=6), nullable=False),
        sa.Column("close", sa.Numeric(precision=18, scale=6), nullable=False),
        sa.Column("volume", sa.BigInteger(), nullable=False),
        sa.Column("is_filled", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("vendor_key", sa.Text(), server_default=VENDOR_KEY_YFINANCE, nullable=False),
        sa.Column("exchange_id", sa.BigInteger(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("high >= low", name="daily_bars_high_at_least_low_check"),
        sa.CheckConstraint(
            '"open" > 0 AND high > 0 AND low > 0 AND close > 0',
            name="daily_bars_prices_positive_check",
        ),
        sa.CheckConstraint("volume >= 0", name="daily_bars_volume_non_negative_check"),
        sa.ForeignKeyConstraint(
            ["symbol_id"], ["symbols.id"], name="daily_bars_symbol_id_fkey", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["exchange_id", "trade_date"],
            ["trading_days.exchange_id", "trading_days.trade_date"],
            name="daily_bars_exchange_id_trade_date_fkey",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("symbol_id", "trade_date", name="daily_bars_pkey"),
    )
    op.create_index("daily_bars_trade_date_idx", "daily_bars", ["trade_date"])
    op.create_index(
        "daily_bars_symbol_date_idx", "daily_bars", ["symbol_id", sa.text("trade_date DESC")]
    )
    op.create_index("daily_bars_exchange_date_idx", "daily_bars", ["exchange_id", "trade_date"])

    op.create_table(
        "data_sync_runs",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("job_id", sa.BigInteger(), nullable=True),
        sa.Column("symbol_id", sa.BigInteger(), nullable=False),
        sa.Column("requested_start", sa.Date(), nullable=False),
        sa.Column("requested_end", sa.Date(), nullable=False),
        sa.Column("bars_inserted", sa.Integer(), server_default="0", nullable=False),
        sa.Column("bars_updated", sa.Integer(), server_default="0", nullable=False),
        sa.Column("missing_trading_days", sa.Integer(), server_default="0", nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("error_code", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "status IN ('succeeded', 'failed')", name="data_sync_runs_status_check"
        ),
        sa.CheckConstraint(
            "bars_inserted >= 0 AND bars_updated >= 0 AND missing_trading_days >= 0",
            name="data_sync_runs_counts_non_negative_check",
        ),
        sa.ForeignKeyConstraint(
            ["symbol_id"], ["symbols.id"], name="data_sync_runs_symbol_id_fkey", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name="data_sync_runs_pkey"),
    )
    op.create_index(
        "data_sync_runs_symbol_created_idx",
        "data_sync_runs",
        ["symbol_id", sa.text("created_at DESC")],
    )

    for table in TRIGGERED_TABLES:
        op.execute(TRIGGER_TEMPLATE.format(table=table))

    op.execute(
        sa.text(
            "INSERT INTO exchanges (key, label, currency_code, timezone_name, "
            "trading_days_per_year) VALUES (:key, :label, :currency, :tz, :days)"
        ).bindparams(
            key=NSE_KEY,
            label=NSE_LABEL,
            currency=NSE_CURRENCY_CODE,
            tz=NSE_TIMEZONE_NAME,
            days=NSE_TRADING_DAYS_PER_YEAR,
        )
    )


def downgrade() -> None:
    op.drop_table("data_sync_runs")
    op.drop_table("daily_bars")
    op.drop_table("trading_days")
    op.drop_table("symbols")
    op.drop_table("exchanges")
    op.execute("DROP FUNCTION IF EXISTS set_updated_at()")
