"""Indicator configurations in Postgres (S-25.2 G-1).

insert_active clears the previous active flag and inserts the next version in
one transaction, in that order. The order is not a preference: a partial
unique index allows one row per indicator with is_active true, so inserting
first would collide with the row that is about to be retired, and committing
the clear separately would leave a window in which the indicator has no active
configuration and every new plot resolves to nothing.

Both insert_active and delete serialize on a transaction-scoped advisory lock
keyed by the indicator. Without it two concurrent saves of the same indicator
both retire the row they read and both insert an active one, which the partial
unique index then rejects as a 500 rather than the second save queueing behind
the first; and a pin written between delete's pin count and its DELETE would
surface the foreign key instead of ERR_INDICATOR_CONFIG_IN_USE. The lock is
per indicator key, so saves of different indicators never wait on each other.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Final

from sqlalchemy import delete as delete_statement
from sqlalchemy import func, select, text, update
from sqlalchemy.orm import Session, sessionmaker

from app.constants.indicators import FIRST_INDICATOR_CONFIG_VERSION
from app.exceptions.indicator_config_active_error import IndicatorConfigActiveError
from app.exceptions.indicator_config_in_use_error import IndicatorConfigInUseError
from app.exceptions.unknown_indicator_config_error import UnknownIndicatorConfigError
from app.models.api.indicator_config_record import IndicatorConfigRecord
from app.models.api.indicator_config_usage import IndicatorConfigUsage
from app.models.orm.indicator_config import IndicatorConfig
from app.models.orm.indicator_config_strategy_version import IndicatorConfigStrategyVersion
from app.models.orm.strategy import Strategy
from app.models.orm.strategy_version import StrategyVersion
from app.repositories.indicator_config_repository import IndicatorConfigRepository

_LOCK_KEY_PARAMETER: Final = "indicator_key"

_CONFIG_COLUMNS = (
    IndicatorConfig.id,
    IndicatorConfig.indicator_key,
    IndicatorConfig.version_number,
    IndicatorConfig.parameters,
    IndicatorConfig.plot_axis,
    IndicatorConfig.warmup_bars,
    IndicatorConfig.reading_note,
    IndicatorConfig.caveat_note,
    IndicatorConfig.is_active,
    IndicatorConfig.created_at,
    IndicatorConfig.updated_at,
)
_USAGE_COLUMNS = (
    Strategy.id,
    Strategy.name,
    Strategy.kind,
    StrategyVersion.id,
    StrategyVersion.version_number,
    IndicatorConfig.id,
    IndicatorConfig.version_number,
    IndicatorConfig.parameters,
    IndicatorConfigStrategyVersion.column_name,
)
NEWEST_VERSION_FIRST: Final = IndicatorConfig.version_number.desc()
NEWEST_STRATEGY_VERSION_FIRST: Final = StrategyVersion.id.desc()


class PostgresIndicatorConfigRepository(IndicatorConfigRepository):
    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def get(self, indicator_config_id: int) -> IndicatorConfigRecord:
        statement = select(*_CONFIG_COLUMNS).where(IndicatorConfig.id == indicator_config_id)
        with self._session_factory() as session:
            row = session.execute(statement).one_or_none()
        if row is None:
            raise UnknownIndicatorConfigError(details={"indicator_config_id": indicator_config_id})
        return self._to_record(row)

    def get_many(self, indicator_config_ids: tuple[int, ...]) -> tuple[IndicatorConfigRecord, ...]:
        if not indicator_config_ids:
            return ()
        statement = select(*_CONFIG_COLUMNS).where(IndicatorConfig.id.in_(indicator_config_ids))
        with self._session_factory() as session:
            rows = session.execute(statement).all()
        by_id = {row[0]: self._to_record(row) for row in rows}
        for indicator_config_id in indicator_config_ids:
            if indicator_config_id not in by_id:
                raise UnknownIndicatorConfigError(
                    details={"indicator_config_id": indicator_config_id}
                )
        return tuple(by_id[indicator_config_id] for indicator_config_id in indicator_config_ids)

    def get_active(self, indicator_key: str) -> IndicatorConfigRecord | None:
        statement = select(*_CONFIG_COLUMNS).where(
            IndicatorConfig.indicator_key == indicator_key,
            IndicatorConfig.is_active.is_(True),
        )
        with self._session_factory() as session:
            row = session.execute(statement).one_or_none()
        return None if row is None else self._to_record(row)

    def list_active(self) -> tuple[IndicatorConfigRecord, ...]:
        statement = (
            select(*_CONFIG_COLUMNS)
            .where(IndicatorConfig.is_active.is_(True))
            .order_by(IndicatorConfig.indicator_key)
        )
        with self._session_factory() as session:
            rows = session.execute(statement).all()
        return tuple(self._to_record(row) for row in rows)

    def list_for_indicator(self, indicator_key: str) -> tuple[IndicatorConfigRecord, ...]:
        statement = (
            select(*_CONFIG_COLUMNS)
            .where(IndicatorConfig.indicator_key == indicator_key)
            .order_by(NEWEST_VERSION_FIRST)
        )
        with self._session_factory() as session:
            rows = session.execute(statement).all()
        return tuple(self._to_record(row) for row in rows)

    def insert_active(self, record: IndicatorConfigRecord) -> IndicatorConfigRecord:
        with self._session_factory() as session:
            self._lock_indicator(session, record.indicator_key)
            session.execute(
                update(IndicatorConfig)
                .where(
                    IndicatorConfig.indicator_key == record.indicator_key,
                    IndicatorConfig.is_active.is_(True),
                )
                .values(is_active=False, updated_at=func.now())
            )
            highest = session.execute(
                select(func.max(IndicatorConfig.version_number)).where(
                    IndicatorConfig.indicator_key == record.indicator_key
                )
            ).scalar()
            row = IndicatorConfig(
                indicator_key=record.indicator_key,
                version_number=(
                    FIRST_INDICATOR_CONFIG_VERSION
                    if highest is None
                    else highest + FIRST_INDICATOR_CONFIG_VERSION
                ),
                parameters=record.parameters,
                plot_axis=record.plot_axis,
                warmup_bars=record.warmup_bars,
                reading_note=record.reading_note,
                caveat_note=record.caveat_note,
                is_active=True,
            )
            session.add(row)
            session.commit()
            indicator_config_id = row.id
        return self.get(indicator_config_id)

    def delete(self, indicator_key: str, version_number: int) -> None:
        details = {"indicator_key": indicator_key, "version_number": version_number}
        with self._session_factory() as session:
            self._lock_indicator(session, indicator_key)
            row = session.execute(
                select(IndicatorConfig.id, IndicatorConfig.is_active).where(
                    IndicatorConfig.indicator_key == indicator_key,
                    IndicatorConfig.version_number == version_number,
                )
            ).one_or_none()
            if row is None:
                raise UnknownIndicatorConfigError(details=details)
            if row.is_active:
                raise IndicatorConfigActiveError(details=details)
            pin_count = session.execute(
                select(func.count())
                .select_from(IndicatorConfigStrategyVersion)
                .where(IndicatorConfigStrategyVersion.indicator_config_id == row.id)
            ).scalar_one()
            if pin_count:
                raise IndicatorConfigInUseError(details={**details, "pinned_by": pin_count})
            session.execute(delete_statement(IndicatorConfig).where(IndicatorConfig.id == row.id))
            session.commit()

    @staticmethod
    def _lock_indicator(session: Session, indicator_key: str) -> None:
        """Serializes the read-then-write sequences that the partial unique
        index and the pin foreign key would otherwise turn into a 500. Released
        with the transaction, so no path has to remember to unlock."""
        session.execute(
            text(f"SELECT pg_advisory_xact_lock(hashtext(:{_LOCK_KEY_PARAMETER}))"),
            {_LOCK_KEY_PARAMETER: indicator_key},
        )

    def pinned_counts(self, indicator_key: str | None = None) -> dict[int, int]:
        statement = (
            select(
                IndicatorConfigStrategyVersion.indicator_config_id,
                func.count(func.distinct(IndicatorConfigStrategyVersion.strategy_version_id)),
            )
            .join(
                IndicatorConfig,
                IndicatorConfig.id == IndicatorConfigStrategyVersion.indicator_config_id,
            )
            .group_by(IndicatorConfigStrategyVersion.indicator_config_id)
        )
        if indicator_key is not None:
            statement = statement.where(IndicatorConfig.indicator_key == indicator_key)
        with self._session_factory() as session:
            rows = session.execute(statement).all()
        return {row[0]: row[1] for row in rows}

    def version_counts(self) -> dict[str, int]:
        statement = select(IndicatorConfig.indicator_key, func.count()).group_by(
            IndicatorConfig.indicator_key
        )
        with self._session_factory() as session:
            rows = session.execute(statement).all()
        return {row[0]: row[1] for row in rows}

    def pinned_counts_by_indicator(self) -> dict[str, int]:
        statement = (
            select(
                IndicatorConfig.indicator_key,
                func.count(func.distinct(IndicatorConfigStrategyVersion.strategy_version_id)),
            )
            .join(
                IndicatorConfigStrategyVersion,
                IndicatorConfig.id == IndicatorConfigStrategyVersion.indicator_config_id,
            )
            .group_by(IndicatorConfig.indicator_key)
        )
        with self._session_factory() as session:
            rows = session.execute(statement).all()
        return {row[0]: row[1] for row in rows}

    def list_usages(self, indicator_key: str) -> tuple[IndicatorConfigUsage, ...]:
        statement = (
            self._usage_statement()
            .where(IndicatorConfig.indicator_key == indicator_key)
            .order_by(NEWEST_STRATEGY_VERSION_FIRST)
        )
        with self._session_factory() as session:
            rows = session.execute(statement).all()
        return tuple(self._to_usage(row) for row in rows)

    def list_pins_for_version(self, strategy_version_id: int) -> tuple[IndicatorConfigUsage, ...]:
        statement = (
            self._usage_statement()
            .where(IndicatorConfigStrategyVersion.strategy_version_id == strategy_version_id)
            .order_by(IndicatorConfigStrategyVersion.column_name)
        )
        with self._session_factory() as session:
            rows = session.execute(statement).all()
        return tuple(self._to_usage(row) for row in rows)

    @staticmethod
    def _usage_statement() -> Any:
        return (
            select(*_USAGE_COLUMNS)
            .join(
                IndicatorConfig,
                IndicatorConfig.id == IndicatorConfigStrategyVersion.indicator_config_id,
            )
            .join(
                StrategyVersion,
                StrategyVersion.id == IndicatorConfigStrategyVersion.strategy_version_id,
            )
            .join(Strategy, Strategy.id == StrategyVersion.strategy_id)
        )

    @staticmethod
    def _to_record(row: Sequence[Any]) -> IndicatorConfigRecord:
        (
            indicator_config_id,
            indicator_key,
            version_number,
            parameters,
            plot_axis,
            warmup_bars,
            reading_note,
            caveat_note,
            is_active,
            created_at,
            updated_at,
        ) = row
        return IndicatorConfigRecord(
            id=indicator_config_id,
            indicator_key=indicator_key,
            version_number=version_number,
            parameters=parameters,
            plot_axis=plot_axis,
            warmup_bars=warmup_bars,
            reading_note=reading_note,
            caveat_note=caveat_note,
            is_active=is_active,
            created_at=created_at,
            updated_at=updated_at,
        )

    @staticmethod
    def _to_usage(row: Sequence[Any]) -> IndicatorConfigUsage:
        (
            strategy_id,
            strategy_name,
            strategy_kind,
            strategy_version_id,
            strategy_version_number,
            indicator_config_id,
            indicator_config_version_number,
            parameters,
            column_name,
        ) = row
        return IndicatorConfigUsage(
            strategy_id=strategy_id,
            strategy_name=strategy_name,
            strategy_kind=strategy_kind,
            strategy_version_id=strategy_version_id,
            strategy_version_number=strategy_version_number,
            indicator_config_id=indicator_config_id,
            indicator_config_version_number=indicator_config_version_number,
            parameters=parameters,
            column_name=column_name,
        )
