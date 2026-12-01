"""Trained model artifacts in Postgres (S-6.17.4/5, S-7.6).

insert_superseding marks every previous artifact for the version superseded and
inserts the new one in one transaction, in that order. The order is not a
preference: a partial unique index allows one row per version with a null
superseded_at, so inserting first would collide with the row that is about to
be retired, and committing the update separately would leave a window in which
the version has no active artifact.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Final

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, sessionmaker

from app.exceptions.trained_model_missing_error import TrainedModelMissingError
from app.models.api.artifact_inventory_row import ArtifactInventoryRow
from app.models.api.artifact_location import ArtifactLocation
from app.models.api.stored_artifact import StoredArtifact
from app.models.api.trained_model_record import TrainedModelRecord
from app.models.orm.strategy import Strategy
from app.models.orm.strategy_version import StrategyVersion
from app.models.orm.trained_model import TrainedModel
from app.repositories.trained_model_repository import TrainedModelRepository

_MODEL_COLUMNS = (
    TrainedModel.id,
    TrainedModel.strategy_version_id,
    TrainedModel.learner_key,
    TrainedModel.artifact_path,
    TrainedModel.artifact_sha256,
    TrainedModel.artifact_format_version,
    TrainedModel.feature_columns,
    TrainedModel.trained_rows,
    TrainedModel.selection_mode,
    TrainedModel.fitted_on,
    TrainedModel.hyperparameters,
    TrainedModel.training_seconds,
    TrainedModel.buy_threshold,
    TrainedModel.sell_threshold,
    TrainedModel.search_run_id,
    TrainedModel.selected_trial_id,
    TrainedModel.job_id,
    TrainedModel.created_at,
    TrainedModel.superseded_at,
)
NEWEST_FIRST: Final = TrainedModel.id.desc()


class PostgresTrainedModelRepository(TrainedModelRepository):
    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def active_for_version(self, strategy_version_id: int) -> TrainedModelRecord | None:
        statement = select(*_MODEL_COLUMNS).where(
            TrainedModel.strategy_version_id == strategy_version_id,
            TrainedModel.superseded_at.is_(None),
        )
        with self._session_factory() as session:
            row = session.execute(statement).one_or_none()
        return None if row is None else self._to_record(row)

    def list_inventory(self) -> tuple[ArtifactInventoryRow, ...]:
        statement = (
            select(
                TrainedModel.id,
                TrainedModel.strategy_version_id,
                Strategy.name,
                StrategyVersion.version_number,
                TrainedModel.learner_key,
                TrainedModel.artifact_path,
                TrainedModel.artifact_sha256,
                TrainedModel.created_at,
                TrainedModel.superseded_at,
            )
            .join(StrategyVersion, StrategyVersion.id == TrainedModel.strategy_version_id)
            .join(Strategy, Strategy.id == StrategyVersion.strategy_id)
            .order_by(TrainedModel.id.desc())
        )
        with self._session_factory() as session:
            rows = session.execute(statement).all()
        return tuple(
            ArtifactInventoryRow(
                trained_model_id=row[0],
                strategy_version_id=row[1],
                strategy_name=row[2],
                version_number=row[3],
                learner_key=row[4],
                relative_path=row[5],
                artifact_sha256=row[6],
                saved_at=row[7],
                superseded_at=row[8],
            )
            for row in rows
        )

    def list_stored_artifacts(self) -> tuple[StoredArtifact, ...]:
        statement = select(
            TrainedModel.id, TrainedModel.artifact_path, TrainedModel.artifact_sha256
        ).order_by(TrainedModel.id)
        with self._session_factory() as session:
            rows = session.execute(statement).all()
        return tuple(
            StoredArtifact(
                trained_model_id=row.id,
                location=ArtifactLocation(
                    relative_path=row.artifact_path, sha256=row.artifact_sha256
                ),
            )
            for row in rows
        )

    def get(self, trained_model_id: int) -> TrainedModelRecord:
        statement = select(*_MODEL_COLUMNS).where(TrainedModel.id == trained_model_id)
        with self._session_factory() as session:
            row = session.execute(statement).one_or_none()
        if row is None:
            raise TrainedModelMissingError(details={"trained_model_id": trained_model_id})
        return self._to_record(row)

    def insert_superseding(self, record: TrainedModelRecord) -> TrainedModelRecord:
        with self._session_factory() as session:
            session.execute(
                update(TrainedModel)
                .where(
                    TrainedModel.strategy_version_id == record.strategy_version_id,
                    TrainedModel.superseded_at.is_(None),
                )
                .values(superseded_at=func.now(), updated_at=func.now())
            )
            row = TrainedModel(
                strategy_version_id=record.strategy_version_id,
                job_id=record.job_id,
                learner_key=record.learner_key,
                artifact_path=record.artifact_path,
                artifact_sha256=record.artifact_sha256,
                artifact_format_version=record.artifact_format_version,
                feature_columns=list(record.feature_columns),
                buy_threshold=record.buy_threshold,
                sell_threshold=record.sell_threshold,
                trained_rows=record.trained_rows,
                search_run_id=record.search_run_id,
                selected_trial_id=record.selected_trial_id,
                selection_mode=record.selection_mode,
                fitted_on=record.fitted_on,
                hyperparameters=record.hyperparameters,
                training_seconds=record.training_seconds,
            )
            session.add(row)
            session.commit()
            trained_model_id = row.id
        return self.get(trained_model_id)

    def list_for_version(self, strategy_version_id: int) -> tuple[TrainedModelRecord, ...]:
        statement = (
            select(*_MODEL_COLUMNS)
            .where(TrainedModel.strategy_version_id == strategy_version_id)
            .order_by(NEWEST_FIRST)
        )
        with self._session_factory() as session:
            rows = session.execute(statement).all()
        return tuple(self._to_record(row) for row in rows)

    @staticmethod
    def _to_record(row: Sequence[Any]) -> TrainedModelRecord:
        (
            trained_model_id,
            strategy_version_id,
            learner_key,
            artifact_path,
            artifact_sha256,
            artifact_format_version,
            feature_columns,
            trained_rows,
            selection_mode,
            fitted_on,
            hyperparameters,
            training_seconds,
            buy_threshold,
            sell_threshold,
            search_run_id,
            selected_trial_id,
            job_id,
            created_at,
            superseded_at,
        ) = row
        return TrainedModelRecord(
            id=trained_model_id,
            strategy_version_id=strategy_version_id,
            learner_key=learner_key,
            artifact_path=artifact_path,
            artifact_sha256=artifact_sha256,
            artifact_format_version=artifact_format_version,
            feature_columns=tuple(feature_columns),
            trained_rows=trained_rows,
            selection_mode=selection_mode,
            fitted_on=fitted_on,
            hyperparameters=hyperparameters,
            training_seconds=training_seconds,
            buy_threshold=buy_threshold,
            sell_threshold=sell_threshold,
            search_run_id=search_run_id,
            selected_trial_id=selected_trial_id,
            job_id=job_id,
            created_at=created_at,
            superseded_at=superseded_at,
        )
