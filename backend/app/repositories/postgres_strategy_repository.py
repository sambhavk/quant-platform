"""Strategies and their versions in Postgres (S-7.5, S-6.16).

Every statement selects explicit columns and is built from SQLAlchemy
constructs with bound parameters; no SQL is assembled from strings (S-14).

A create and an add-version are each one transaction: the version row and the
strategies.current_version_id that points at it are written together, because a
strategy whose pointer is null for a moment is a strategy the list endpoint
would show as unusable. The partial unique index on the name is the authority
on duplicates rather than a pre-read, which is why the IntegrityError it raises
is translated here instead of being guessed at beforehand.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Any, Final

from sqlalchemy import Select, func, select, update
from sqlalchemy import text as sa_text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.constants.market import PERIOD_TEST
from app.constants.strategies import (
    CONFIG_FIELD_COLUMN_NAME,
    CONFIG_FIELD_INDICATOR_CONFIG_ID,
    CONFIG_FIELD_INDICATORS,
    CONFIG_FIELD_LEARNER_KEY,
)
from app.exceptions.strategy_already_archived_error import StrategyAlreadyArchivedError
from app.exceptions.strategy_name_taken_error import StrategyNameTakenError
from app.exceptions.strategy_not_found_error import StrategyNotFoundError
from app.exceptions.strategy_version_not_found_error import StrategyVersionNotFoundError
from app.exceptions.unknown_indicator_config_error import UnknownIndicatorConfigError
from app.models.api.strategy_aggregates import StrategyAggregates
from app.models.api.strategy_summary import StrategySummary
from app.models.api.strategy_version_label import StrategyVersionLabel
from app.models.api.strategy_version_summary import StrategyVersionSummary
from app.models.api.strategy_version_view import StrategyVersionView
from app.models.orm.backtest_run import BacktestRun
from app.models.orm.exchange import Exchange
from app.models.orm.indicator_config_strategy_version import IndicatorConfigStrategyVersion
from app.models.orm.strategy import Strategy
from app.models.orm.strategy_version import StrategyVersion
from app.models.orm.symbol import Symbol
from app.models.orm.trained_model import TrainedModel
from app.repositories.strategy_read_repository import StrategyReadRepository
from app.repositories.strategy_write_repository import StrategyWriteRepository

ACTIVE_NAME_INDEX: Final = "strategies_active_name_idx"
# The pin table's foreign key to indicator_configs. A version saved while
# another request deletes the configuration it names fails here, and the
# honest answer is that the configuration no longer exists.
PIN_CONFIG_FOREIGN_KEY: Final = "indicator_configs_strategy_versions_indicator_config_id_fkey"


def _constraint_of(error: IntegrityError) -> str | None:
    """Which constraint Postgres names in the violation, so one IntegrityError
    handler can tell a duplicate name from a vanished indicator configuration."""
    return getattr(getattr(error.orig, "diag", None), "constraint_name", None)


FIRST_VERSION_NUMBER: Final = 1
# The version number a strategy with no versions counts up from, which is
# not the same zero as the aggregates' empty count.
NO_VERSIONS_YET = 0
NO_ACTIVE_MODELS = 0

_STRATEGY_COLUMNS = (
    Strategy.id,
    Strategy.name,
    Strategy.description,
    Strategy.kind,
    Strategy.symbol_id,
    Strategy.current_version_id,
    Strategy.archived_at,
    Strategy.created_at,
    Strategy.updated_at,
    Symbol.symbol,
    Exchange.key,
)
_VERSION_COLUMNS = (
    StrategyVersion.id,
    StrategyVersion.strategy_id,
    StrategyVersion.version_number,
    StrategyVersion.config_schema_version,
    StrategyVersion.config,
    StrategyVersion.resolved_parameters,
    StrategyVersion.training_start,
    StrategyVersion.training_end,
    StrategyVersion.validation_start,
    StrategyVersion.validation_end,
    StrategyVersion.allow_short,
    StrategyVersion.seed,
    StrategyVersion.created_at,
)


class PostgresStrategyRepository(StrategyReadRepository, StrategyWriteRepository):
    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    # --- reads -------------------------------------------------------------

    def list_version_labels(
        self, strategy_version_ids: Sequence[int]
    ) -> dict[int, StrategyVersionLabel]:
        if not strategy_version_ids:
            return {}
        statement = (
            select(
                StrategyVersion.id,
                Strategy.name,
                Symbol.symbol,
                StrategyVersion.version_number,
            )
            .join(Strategy, Strategy.id == StrategyVersion.strategy_id)
            .join(Symbol, Symbol.id == Strategy.symbol_id)
            .where(StrategyVersion.id.in_(strategy_version_ids))
        )
        with self._session_factory() as session:
            rows = session.execute(statement).all()
        return {
            int(row[0]): StrategyVersionLabel(
                strategy_version_id=int(row[0]),
                strategy_name=row[1],
                symbol=row[2],
                version_number=row[3],
            )
            for row in rows
        }

    def get_version_view(self, strategy_version_id: int) -> StrategyVersionView:
        statement = (
            select(
                StrategyVersion.id,
                StrategyVersion.strategy_id,
                StrategyVersion.version_number,
                Strategy.kind,
                StrategyVersion.config,
                StrategyVersion.resolved_parameters,
                StrategyVersion.allow_short,
                StrategyVersion.seed,
                Symbol.id,
                Symbol.symbol,
                Exchange.key,
                Exchange.id,
                StrategyVersion.training_start,
                StrategyVersion.training_end,
                StrategyVersion.validation_start,
                StrategyVersion.validation_end,
            )
            .join(Strategy, Strategy.id == StrategyVersion.strategy_id)
            .join(Symbol, Symbol.id == Strategy.symbol_id)
            .join(Exchange, Exchange.id == Symbol.exchange_id)
            .where(StrategyVersion.id == strategy_version_id)
        )
        with self._session_factory() as session:
            row = session.execute(statement).one_or_none()
        if row is None:
            raise StrategyVersionNotFoundError(details={"strategy_version_id": strategy_version_id})
        (
            version_id,
            strategy_id,
            version_number,
            kind,
            config,
            resolved_parameters,
            allow_short,
            seed,
            symbol_id,
            symbol,
            exchange_key,
            exchange_id,
            training_start,
            training_end,
            validation_start,
            validation_end,
        ) = row
        return StrategyVersionView(
            strategy_version_id=version_id,
            strategy_id=strategy_id,
            version_number=version_number,
            kind=kind,
            config=config,
            resolved_parameters=resolved_parameters,
            allow_short=allow_short,
            seed=seed,
            symbol_id=symbol_id,
            symbol=symbol,
            exchange_key=exchange_key,
            exchange_id=exchange_id,
            training_start=training_start,
            training_end=training_end,
            validation_start=validation_start,
            validation_end=validation_end,
        )

    def list_strategies(
        self,
        limit: int,
        offset: int,
        kind: str | None = None,
        include_archived: bool = False,
    ) -> tuple[StrategySummary, ...]:
        statement = self._strategy_select().order_by(Strategy.id.desc()).limit(limit).offset(offset)
        if kind is not None:
            statement = statement.where(Strategy.kind == kind)
        if not include_archived:
            statement = statement.where(Strategy.archived_at.is_(None))
        with self._session_factory() as session:
            rows = session.execute(statement).all()
        return tuple(self._to_summary(row) for row in rows)

    def list_aggregates(self, strategy_ids: Sequence[int]) -> dict[int, StrategyAggregates]:
        """Every count and flag the Strategies table prints, for a whole page,
        as correlated subqueries on one row per strategy (S-25.2 G-3). Six
        round trips per row is what this replaces.

        `learner_key` is read out of the newest version's config rather than
        from a trained model, because the table has to name the learner a
        version declares before anything has been fitted.

        `best_sharpe` is the best **test**-period Sharpe. A run writes one row
        per period it covered, and the training period of a fitted model
        nearly always scores best, so the maximum over every row would print
        an in-sample number under a column the Strategies screen reads as
        "how well does this do". `run_count` deliberately stays a count of
        rows, because that is what the Runs list's own total counts."""
        if not strategy_ids:
            return {}
        newest = (
            select(func.max(StrategyVersion.version_number))
            .where(StrategyVersion.strategy_id == Strategy.id)
            .correlate(Strategy)
            .scalar_subquery()
        )
        newest_version = (
            select(StrategyVersion.id)
            .where(
                StrategyVersion.strategy_id == Strategy.id,
                StrategyVersion.version_number == newest,
            )
            .correlate(Strategy)
            .scalar_subquery()
        )
        statement = select(
            Strategy.id,
            select(func.count())
            .select_from(StrategyVersion)
            .where(StrategyVersion.strategy_id == Strategy.id)
            .correlate(Strategy)
            .scalar_subquery(),
            newest_version,
            newest,
            select(StrategyVersion.config[CONFIG_FIELD_LEARNER_KEY].astext)
            .where(StrategyVersion.id == newest_version)
            .correlate(Strategy)
            .scalar_subquery(),
            select(func.count())
            .select_from(BacktestRun)
            .join(StrategyVersion, StrategyVersion.id == BacktestRun.strategy_version_id)
            .where(StrategyVersion.strategy_id == Strategy.id)
            .correlate(Strategy)
            .scalar_subquery(),
            select(func.max(BacktestRun.sharpe_ratio))
            .select_from(BacktestRun)
            .join(StrategyVersion, StrategyVersion.id == BacktestRun.strategy_version_id)
            .where(
                StrategyVersion.strategy_id == Strategy.id,
                BacktestRun.period == PERIOD_TEST,
            )
            .correlate(Strategy)
            .scalar_subquery(),
            func.greatest(
                Strategy.updated_at,
                select(func.max(StrategyVersion.created_at))
                .where(StrategyVersion.strategy_id == Strategy.id)
                .correlate(Strategy)
                .scalar_subquery(),
            ),
            select(func.count())
            .select_from(TrainedModel)
            .where(
                TrainedModel.strategy_version_id == newest_version,
                TrainedModel.superseded_at.is_(None),
            )
            .correlate(Strategy)
            .scalar_subquery(),
            select(
                func.coalesce(
                    func.array_agg(IndicatorConfigStrategyVersion.indicator_config_id),
                    sa_text("'{}'::bigint[]"),
                )
            )
            .where(IndicatorConfigStrategyVersion.strategy_version_id == newest_version)
            .correlate(Strategy)
            .scalar_subquery(),
        ).where(Strategy.id.in_(strategy_ids))
        with self._session_factory() as session:
            rows = session.execute(statement).all()
        return {int(row[0]): self._to_aggregates(row) for row in rows}

    @staticmethod
    def _to_aggregates(row: Sequence[Any]) -> StrategyAggregates:
        (
            _strategy_id,
            version_count,
            latest_version_id,
            latest_version_number,
            learner_key,
            run_count,
            best_sharpe,
            changed_at,
            active_model_count,
            pinned_config_ids,
        ) = row
        return StrategyAggregates(
            version_count=int(version_count),
            latest_version_id=latest_version_id,
            latest_version_number=latest_version_number,
            learner_key=learner_key,
            run_count=int(run_count),
            best_sharpe=None if best_sharpe is None else float(best_sharpe),
            changed_at=changed_at,
            has_active_model=int(active_model_count) > NO_ACTIVE_MODELS,
            pinned_indicator_config_ids=tuple(int(value) for value in pinned_config_ids or ()),
        )

    def count_strategies(self, kind: str | None = None, include_archived: bool = False) -> int:
        statement = select(func.count()).select_from(Strategy)
        if kind is not None:
            statement = statement.where(Strategy.kind == kind)
        if not include_archived:
            statement = statement.where(Strategy.archived_at.is_(None))
        with self._session_factory() as session:
            return int(session.execute(statement).scalar_one())

    def list_versions(
        self, strategy_id: int, limit: int, offset: int
    ) -> tuple[StrategyVersionSummary, ...]:
        with self._session_factory() as session:
            self._load_summary(session, strategy_id)
            statement = (
                select(*_VERSION_COLUMNS)
                .where(StrategyVersion.strategy_id == strategy_id)
                .order_by(StrategyVersion.version_number.desc())
                .limit(limit)
                .offset(offset)
            )
            rows = session.execute(statement).all()
        return tuple(self._to_version_summary(row) for row in rows)

    def count_versions(self, strategy_id: int) -> int:
        statement = (
            select(func.count())
            .select_from(StrategyVersion)
            .where(StrategyVersion.strategy_id == strategy_id)
        )
        with self._session_factory() as session:
            self._load_summary(session, strategy_id)
            return int(session.execute(statement).scalar_one())

    def get_with_versions(self, strategy_id: int) -> StrategySummary:
        with self._session_factory() as session:
            summary = self._load_summary(session, strategy_id)
            versions = self._load_versions(session, strategy_id)
        return StrategySummary(
            name=summary.name,
            kind=summary.kind,
            symbol_id=summary.symbol_id,
            description=summary.description,
            symbol=summary.symbol,
            exchange_key=summary.exchange_key,
            id=summary.id,
            current_version_id=summary.current_version_id,
            archived_at=summary.archived_at,
            created_at=summary.created_at,
            updated_at=summary.updated_at,
            versions=versions,
        )

    # --- writes ------------------------------------------------------------

    def create(
        self, strategy: StrategySummary, version: StrategyVersionSummary | None = None
    ) -> StrategySummary:
        """One transaction whether or not a first version comes with it. A
        strategy saved without one is a draft the Strategies table shows as
        `draft_only` (decision D-A); `strategies.current_version_id` is
        nullable already, so nothing in the schema had to change."""
        with self._session_factory() as session:
            row = Strategy(
                name=strategy.name,
                description=strategy.description,
                kind=strategy.kind,
                symbol_id=strategy.symbol_id,
            )
            session.add(row)
            try:
                session.flush()
            except IntegrityError as error:
                session.rollback()
                raise self._translate(error, strategy.name) from error
            if version is not None:
                version_row = self._insert_version(session, row.id, FIRST_VERSION_NUMBER, version)
                row.current_version_id = version_row.id
            session.commit()
            strategy_id = row.id
        return self.get_with_versions(strategy_id)

    def add_version(
        self, strategy_id: int, version: StrategyVersionSummary
    ) -> StrategyVersionSummary:
        with self._session_factory() as session:
            self._lock_strategy(session, strategy_id)
            next_number = self._next_version_number(session, strategy_id)
            version_row = self._insert_version(session, strategy_id, next_number, version)
            session.execute(
                update(Strategy)
                .where(Strategy.id == strategy_id)
                .values(current_version_id=version_row.id, updated_at=func.now())
            )
            session.commit()
            return self._to_version_summary(
                (
                    version_row.id,
                    version_row.strategy_id,
                    version_row.version_number,
                    version_row.config_schema_version,
                    version_row.config,
                    version_row.resolved_parameters,
                    version_row.training_start,
                    version_row.training_end,
                    version_row.validation_start,
                    version_row.validation_end,
                    version_row.allow_short,
                    version_row.seed,
                    version_row.created_at,
                )
            )

    def archive(self, strategy_id: int) -> StrategySummary:
        with self._session_factory() as session:
            archived_at = self._lock_strategy(session, strategy_id)
            if archived_at is not None:
                raise StrategyAlreadyArchivedError(
                    details={"strategy_id": strategy_id, "archived_at": str(archived_at)}
                )
            session.execute(
                update(Strategy)
                .where(Strategy.id == strategy_id)
                .values(archived_at=func.now(), updated_at=func.now())
            )
            session.commit()
            return self._load_summary(session, strategy_id)

    # --- helpers -----------------------------------------------------------

    @staticmethod
    def _strategy_select() -> Select[*tuple[Any, ...]]:
        return (
            select(*_STRATEGY_COLUMNS)
            .join(Symbol, Symbol.id == Strategy.symbol_id)
            .join(Exchange, Exchange.id == Symbol.exchange_id)
        )

    def _load_summary(self, session: Session, strategy_id: int) -> StrategySummary:
        row = session.execute(
            self._strategy_select().where(Strategy.id == strategy_id)
        ).one_or_none()
        if row is None:
            raise StrategyNotFoundError(details={"strategy_id": strategy_id})
        return self._to_summary(row)

    def _load_versions(
        self, session: Session, strategy_id: int
    ) -> tuple[StrategyVersionSummary, ...]:
        statement = (
            select(*_VERSION_COLUMNS)
            .where(StrategyVersion.strategy_id == strategy_id)
            .order_by(StrategyVersion.version_number.desc())
        )
        return tuple(self._to_version_summary(row) for row in session.execute(statement).all())

    @staticmethod
    def _lock_strategy(session: Session, strategy_id: int) -> datetime | None:
        """Locks the strategy row, which both proves it exists and serializes
        the version numbering against a concurrent add_version."""
        statement = select(Strategy.archived_at).where(Strategy.id == strategy_id).with_for_update()
        row = session.execute(statement).one_or_none()
        if row is None:
            raise StrategyNotFoundError(details={"strategy_id": strategy_id})
        return row[0]

    @staticmethod
    def _next_version_number(session: Session, strategy_id: int) -> int:
        statement = select(
            func.coalesce(func.max(StrategyVersion.version_number), NO_VERSIONS_YET)
        ).where(StrategyVersion.strategy_id == strategy_id)
        return int(session.execute(statement).scalar_one()) + 1

    @classmethod
    def _insert_version(
        cls,
        session: Session,
        strategy_id: int,
        version_number: int,
        version: StrategyVersionSummary,
    ) -> StrategyVersion:
        row = StrategyVersion(
            strategy_id=strategy_id,
            version_number=version_number,
            config_schema_version=version.config_schema_version,
            config=version.config,
            resolved_parameters=version.resolved_parameters,
            training_start=version.training_start,
            training_end=version.training_end,
            validation_start=version.validation_start,
            validation_end=version.validation_end,
            allow_short=version.allow_short,
            seed=version.seed,
        )
        session.add(row)
        session.flush()
        cls._insert_indicator_pins(session, row.id, version.config)
        return row

    @classmethod
    def _insert_indicator_pins(
        cls, session: Session, strategy_version_id: int, config: dict[str, Any]
    ) -> None:
        """The join rows the indicator screens read (S-25.2 G-1), written in
        the version's own transaction so a version can never exist without the
        pins that say which indicator configurations produced it. A kind whose
        config names no indicators writes none."""
        for entry in config.get(CONFIG_FIELD_INDICATORS, ()):
            session.add(
                IndicatorConfigStrategyVersion(
                    indicator_config_id=entry[CONFIG_FIELD_INDICATOR_CONFIG_ID],
                    strategy_version_id=strategy_version_id,
                    column_name=entry[CONFIG_FIELD_COLUMN_NAME],
                )
            )
        try:
            session.flush()
        except IntegrityError as error:
            session.rollback()
            raise cls._translate_pin(error, config) from error

    @staticmethod
    def _translate(error: IntegrityError, name: str) -> Exception:
        if _constraint_of(error) == ACTIVE_NAME_INDEX:
            return StrategyNameTakenError(details={"name": name})
        return error

    @staticmethod
    def _translate_pin(error: IntegrityError, config: dict[str, Any]) -> Exception:
        if _constraint_of(error) != PIN_CONFIG_FOREIGN_KEY:
            return error
        return UnknownIndicatorConfigError(
            details={
                "indicator_config_ids": [
                    entry[CONFIG_FIELD_INDICATOR_CONFIG_ID]
                    for entry in config.get(CONFIG_FIELD_INDICATORS, ())
                ]
            }
        )

    @staticmethod
    def _to_summary(row: Sequence[Any]) -> StrategySummary:
        (
            strategy_id,
            name,
            description,
            kind,
            symbol_id,
            current_version_id,
            archived_at,
            created_at,
            updated_at,
            symbol,
            exchange_key,
        ) = row
        return StrategySummary(
            name=name,
            kind=kind,
            symbol_id=symbol_id,
            description=description,
            symbol=symbol,
            exchange_key=exchange_key,
            id=strategy_id,
            current_version_id=current_version_id,
            archived_at=archived_at,
            created_at=created_at,
            updated_at=updated_at,
        )

    @staticmethod
    def _to_version_summary(row: Sequence[Any]) -> StrategyVersionSummary:
        (
            version_id,
            strategy_id,
            version_number,
            config_schema_version,
            config,
            resolved_parameters,
            training_start,
            training_end,
            validation_start,
            validation_end,
            allow_short,
            seed,
            created_at,
        ) = row
        return StrategyVersionSummary(
            config=config,
            resolved_parameters=resolved_parameters,
            seed=seed,
            allow_short=allow_short,
            config_schema_version=config_schema_version,
            training_start=training_start,
            training_end=training_end,
            validation_start=validation_start,
            validation_end=validation_end,
            id=version_id,
            strategy_id=strategy_id,
            version_number=version_number,
            created_at=created_at,
        )
