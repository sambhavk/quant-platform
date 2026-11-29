"""Hyperparameter search runs and their trials in Postgres (S-6.22.8, S-7.12).

save resolves the circular foreign key between the two tables the way S-7.12
prescribes: the run is inserted with a null recommended_trial_id, the trials
are inserted, then the run is pointed at the recommended trial - all inside one
transaction, so a reader never sees a run whose recommendation dangles and
never sees trials without their run.

The one-recommendation rule is a database invariant: a partial unique index
allows a single is_recommended row per run, so a record carrying two
recommended trials is rejected by Postgres rather than by a convention here.
"""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal
from typing import Any, Final

from sqlalchemy import Select, func, select, update
from sqlalchemy.orm import Session, sessionmaker

from app.exceptions.search_run_not_found_error import SearchRunNotFoundError
from app.models.api.search_run_record import SearchRunRecord
from app.models.api.trial_result import TrialResult
from app.models.api.trial_view import TrialView
from app.models.orm.hyperparameter_search_run import HyperparameterSearchRun
from app.models.orm.hyperparameter_search_trial import HyperparameterSearchTrial
from app.repositories.search_run_repository import SearchRunRepository

# TrialResult carries no timing, because the search service measures a trial's
# cost only when it is asked to; the column is NOT NULL, so an unmeasured trial
# records zero rather than blocking the insert.
UNMEASURED_FIT_SECONDS: Final = Decimal("0")

_RUN_COLUMNS = (
    HyperparameterSearchRun.id,
    HyperparameterSearchRun.strategy_version_id,
    HyperparameterSearchRun.learner_key,
    HyperparameterSearchRun.search_key,
    HyperparameterSearchRun.objective_key,
    HyperparameterSearchRun.training_start,
    HyperparameterSearchRun.training_end,
    HyperparameterSearchRun.validation_start,
    HyperparameterSearchRun.validation_end,
    HyperparameterSearchRun.repeat_count,
    HyperparameterSearchRun.candidate_count,
    HyperparameterSearchRun.abandoned_early,
    HyperparameterSearchRun.standard_error_multiple,
    HyperparameterSearchRun.seed,
    HyperparameterSearchRun.job_id,
    HyperparameterSearchRun.recommended_trial_id,
    HyperparameterSearchRun.created_at,
)
_TRIAL_COLUMNS = (
    HyperparameterSearchTrial.search_run_id,
    HyperparameterSearchTrial.hyperparameters,
    HyperparameterSearchTrial.objective_values,
    HyperparameterSearchTrial.objective_mean,
    HyperparameterSearchTrial.objective_standard_error,
    HyperparameterSearchTrial.is_within_band,
    HyperparameterSearchTrial.is_recommended,
    HyperparameterSearchTrial.rank,
)
# The _TRIAL_COLUMNS block inside a trial-view row, which _to_trial unpacks.
TRIAL_FIELDS_SLICE = slice(1, 1 + len(_TRIAL_COLUMNS))

_TRIAL_VIEW_COLUMNS = (
    HyperparameterSearchTrial.id,
    *_TRIAL_COLUMNS,
    HyperparameterSearchTrial.fit_seconds,
    HyperparameterSearchTrial.epochs_used,
)
_TRIALS_RANKED_FIRST = (
    HyperparameterSearchTrial.rank.asc().nullslast(),
    HyperparameterSearchTrial.id.asc(),
)


class PostgresSearchRunRepository(SearchRunRepository):
    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def save(self, record: SearchRunRecord) -> SearchRunRecord:
        with self._session_factory() as session:
            run = HyperparameterSearchRun(
                strategy_version_id=record.strategy_version_id,
                job_id=record.job_id,
                learner_key=record.learner_key,
                search_key=record.search_key,
                objective_key=record.objective_key,
                training_start=record.training_start,
                training_end=record.training_end,
                validation_start=record.validation_start,
                validation_end=record.validation_end,
                repeat_count=record.repeat_count,
                candidate_count=record.candidate_count,
                abandoned_early=record.abandoned_early,
                standard_error_multiple=record.standard_error_multiple,
                seed=record.seed,
            )
            session.add(run)
            session.flush()
            search_run_id = run.id
            recommended_trial_id = self._insert_trials(session, search_run_id, record.trials)
            session.execute(
                update(HyperparameterSearchRun)
                .where(HyperparameterSearchRun.id == search_run_id)
                .values(recommended_trial_id=recommended_trial_id, updated_at=func.now())
            )
            session.commit()
        return self.get(search_run_id)

    def get(self, search_run_id: int) -> SearchRunRecord:
        statement = select(*_RUN_COLUMNS).where(HyperparameterSearchRun.id == search_run_id)
        with self._session_factory() as session:
            row = session.execute(statement).one_or_none()
            if row is None:
                raise SearchRunNotFoundError(details={"search_run_id": search_run_id})
            trials = self._load_trials(session, (search_run_id,))
        return self._to_record(row, trials.get(search_run_id, ()))

    def list_for_version(self, strategy_version_id: int) -> tuple[SearchRunRecord, ...]:
        statement = (
            select(*_RUN_COLUMNS)
            .where(HyperparameterSearchRun.strategy_version_id == strategy_version_id)
            .order_by(HyperparameterSearchRun.id.desc())
        )
        with self._session_factory() as session:
            rows = session.execute(statement).all()
            trials = self._load_trials(session, tuple(row[0] for row in rows))
        return tuple(self._to_record(row, trials.get(row[0], ())) for row in rows)

    def list_search_runs(
        self, limit: int, offset: int, strategy_version_id: int | None = None
    ) -> tuple[SearchRunRecord, ...]:
        statement = (
            self._filtered(select(*_RUN_COLUMNS), strategy_version_id)
            .order_by(HyperparameterSearchRun.id.desc())
            .limit(limit)
            .offset(offset)
        )
        with self._session_factory() as session:
            rows = session.execute(statement).all()
            trials = self._load_trials(session, tuple(row[0] for row in rows))
        return tuple(self._to_record(row, trials.get(row[0], ())) for row in rows)

    def count_search_runs(self, strategy_version_id: int | None = None) -> int:
        statement = self._filtered(
            select(func.count()).select_from(HyperparameterSearchRun), strategy_version_id
        )
        with self._session_factory() as session:
            return int(session.execute(statement).scalar_one())

    @staticmethod
    def _filtered(
        statement: Select[*tuple[Any, ...]], strategy_version_id: int | None
    ) -> Select[*tuple[Any, ...]]:
        if strategy_version_id is None:
            return statement
        return statement.where(HyperparameterSearchRun.strategy_version_id == strategy_version_id)

    def list_trial_views(self, search_run_id: int) -> tuple[TrialView, ...]:
        statement = (
            select(*_TRIAL_VIEW_COLUMNS)
            .where(HyperparameterSearchTrial.search_run_id == search_run_id)
            .order_by(*_TRIALS_RANKED_FIRST)
        )
        with self._session_factory() as session:
            rows = session.execute(statement).all()
        return tuple(
            TrialView(
                id=int(row[0]),
                search_run_id=int(row[1]),
                result=self._to_trial(row[TRIAL_FIELDS_SLICE]),
                fit_seconds=row[-2],
                epochs_used=row[-1],
            )
            for row in rows
        )

    def get_trial(self, trial_id: int) -> tuple[int, TrialResult]:
        statement = select(*_TRIAL_COLUMNS).where(HyperparameterSearchTrial.id == trial_id)
        with self._session_factory() as session:
            row = session.execute(statement).one_or_none()
        if row is None:
            raise SearchRunNotFoundError(details={"trial_id": trial_id})
        return int(row[0]), self._to_trial(row)

    # --- helpers -----------------------------------------------------------

    @staticmethod
    def _insert_trials(
        session: Session, search_run_id: int, trials: Sequence[TrialResult]
    ) -> int | None:
        recommended_trial_id: int | None = None
        for trial in trials:
            row = HyperparameterSearchTrial(
                search_run_id=search_run_id,
                hyperparameters=trial.hyperparameters,
                objective_values=list(trial.objective_values),
                objective_mean=trial.objective_mean,
                objective_standard_error=trial.objective_standard_error,
                is_within_band=trial.is_within_band,
                is_recommended=trial.is_recommended,
                rank=trial.rank,
                fit_seconds=UNMEASURED_FIT_SECONDS,
            )
            session.add(row)
            session.flush()
            if trial.is_recommended:
                recommended_trial_id = row.id
        return recommended_trial_id

    @classmethod
    def _load_trials(
        cls, session: Session, search_run_ids: Sequence[int]
    ) -> dict[int, tuple[TrialResult, ...]]:
        if not search_run_ids:
            return {}
        statement = (
            select(*_TRIAL_COLUMNS)
            .where(HyperparameterSearchTrial.search_run_id.in_(list(search_run_ids)))
            .order_by(*_TRIALS_RANKED_FIRST)
        )
        grouped: dict[int, tuple[TrialResult, ...]] = {}
        for row in session.execute(statement).all():
            run_id = int(row[0])
            grouped[run_id] = (*grouped.get(run_id, ()), cls._to_trial(row))
        return grouped

    @staticmethod
    def _to_trial(row: Sequence[Any]) -> TrialResult:
        (
            _search_run_id,
            hyperparameters,
            objective_values,
            objective_mean,
            objective_standard_error,
            is_within_band,
            is_recommended,
            rank,
        ) = row
        return TrialResult(
            hyperparameters=hyperparameters,
            objective_values=tuple(objective_values),
            objective_mean=objective_mean,
            objective_standard_error=objective_standard_error,
            is_within_band=is_within_band,
            is_recommended=is_recommended,
            rank=rank,
        )

    @staticmethod
    def _to_record(row: Sequence[Any], trials: tuple[TrialResult, ...]) -> SearchRunRecord:
        (
            search_run_id,
            strategy_version_id,
            learner_key,
            search_key,
            objective_key,
            training_start,
            training_end,
            validation_start,
            validation_end,
            repeat_count,
            candidate_count,
            abandoned_early,
            standard_error_multiple,
            seed,
            job_id,
            recommended_trial_id,
            created_at,
        ) = row
        return SearchRunRecord(
            strategy_version_id=strategy_version_id,
            learner_key=learner_key,
            search_key=search_key,
            objective_key=objective_key,
            training_start=training_start,
            training_end=training_end,
            validation_start=validation_start,
            validation_end=validation_end,
            repeat_count=repeat_count,
            candidate_count=candidate_count,
            abandoned_early=abandoned_early,
            standard_error_multiple=standard_error_multiple,
            seed=seed,
            trials=trials,
            id=search_run_id,
            job_id=job_id,
            recommended_trial_id=recommended_trial_id,
            created_at=created_at,
        )
