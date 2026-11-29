"""The Postgres reader behind PluginKeyRepository (S-15.4).

Each column is named by its mapped attribute rather than by a string, so the
table and column names are read from the model and no identifier is ever
interpolated into SQL. The mapping from column to location is the one place
that knows where keys are stored: a new plugin column is one row here and one
member of PluginKeyLocation, and nothing else changes.
"""

from __future__ import annotations

from typing import Final

from sqlalchemy import select
from sqlalchemy.orm import InstrumentedAttribute, Session, sessionmaker

from app.models.api.plugin_key_location import PluginKeyLocation
from app.models.api.stored_plugin_key import StoredPluginKey
from app.models.orm.backtest_run import BacktestRun
from app.models.orm.daily_bar import DailyBar
from app.models.orm.hyperparameter_search_run import HyperparameterSearchRun
from app.models.orm.job import Job
from app.models.orm.symbol import Symbol
from app.models.orm.trained_model import TrainedModel
from app.repositories.plugin_key_repository import PluginKeyRepository

KEY_COLUMNS: Final[dict[PluginKeyLocation, InstrumentedAttribute[str]]] = {
    PluginKeyLocation.SYMBOL_VENDOR_KEY: Symbol.vendor_key,
    PluginKeyLocation.DAILY_BAR_VENDOR_KEY: DailyBar.vendor_key,
    PluginKeyLocation.BACKTEST_RUN_COST_MODEL_KEY: BacktestRun.cost_model_key,
    PluginKeyLocation.BACKTEST_RUN_IMPACT_MODEL_KEY: BacktestRun.impact_model_key,
    PluginKeyLocation.BACKTEST_RUN_POSITION_SIZER_KEY: BacktestRun.position_sizer_key,
    PluginKeyLocation.BACKTEST_RUN_BENCHMARK_POLICY_KEY: BacktestRun.benchmark_policy_key,
    PluginKeyLocation.BACKTEST_RUN_TIMEFRAME: BacktestRun.timeframe,
    PluginKeyLocation.TRAINED_MODEL_LEARNER_KEY: TrainedModel.learner_key,
    PluginKeyLocation.SEARCH_RUN_LEARNER_KEY: HyperparameterSearchRun.learner_key,
    PluginKeyLocation.SEARCH_RUN_SEARCH_KEY: HyperparameterSearchRun.search_key,
    PluginKeyLocation.SEARCH_RUN_OBJECTIVE_KEY: HyperparameterSearchRun.objective_key,
    PluginKeyLocation.JOB_TYPE: Job.job_type,
}


class PostgresPluginKeyRepository(PluginKeyRepository):
    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def distinct_keys(self) -> tuple[StoredPluginKey, ...]:
        with self._session_factory() as session:
            return tuple(
                StoredPluginKey(location=location, key=key)
                for location, column in KEY_COLUMNS.items()
                for key in sorted(session.scalars(select(column).distinct()).all())
            )
