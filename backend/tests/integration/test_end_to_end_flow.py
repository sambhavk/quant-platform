"""The whole graph, end to end, against a real Postgres and a real artifact
directory: build dependencies, save a strategy, run it through the job worker,
and read the rows back.

These are the cases that prove the composition root actually composes - every
other test exercises one component with its collaborators chosen by the test
itself.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.config.settings import Settings
from app.constants.indicators import (
    INDICATOR_KEY_BOLLINGER_PERCENT_B,
    INDICATOR_KEY_MOMENTUM,
)
from app.constants.jobs import JOB_TYPE_BACKTEST, JOB_TYPE_MODEL_FIT
from app.constants.labeling import LABEL_BUILDER_KEY_FORWARD_RETURN_QUANTILE
from app.constants.learners import LEARNER_KEY_DECISION_TREE
from app.constants.market import ORDERED_PERIODS
from app.constants.simulation import COST_MODEL_KEY_INDIA_EQUITY
from app.constants.strategies import (
    OPERATOR_KEY_CROSSES_ABOVE,
    OPERATOR_KEY_CROSSES_BELOW,
    STRATEGY_KIND_MANUAL,
    STRATEGY_KIND_ML,
)
from app.dependencies import Dependencies, build_dependencies
from app.models.api.backtest_request import BacktestRequest
from app.models.api.hyperparameter_search_payload import HyperparameterSearchPayload
from app.models.api.model_fit_payload import ModelFitPayload
from app.models.api.parameter_choice import ParameterChoice
from app.models.api.strategy_summary import StrategySummary
from app.models.api.strategy_version_summary import StrategyVersionSummary
from app.services.job_worker import JobWorker
from tests.support.recording_progress import RecordingProgress
from tests.support.session_seeding import seed_sessions

pytestmark = pytest.mark.integration

# This case calls the handler directly rather than through the queue, so no
# job row exists for it to key a follow-up on.
UNUSED_JOB_ID = 0

SESSION_COUNT = 500
TRAINING_START_INDEX = 60
TRAINING_END_INDEX = 220
VALIDATION_START_INDEX = 231
VALIDATION_END_INDEX = 340
TEST_START_INDEX = 351
TEST_END_INDEX = 470
STARTING_CAPITAL = Decimal("1000000.00")
# TradeBuilder prices the share count at the first bar of the window and holds
# it constant (S-6.11). On a window whose price rises, a 0.95 fraction then
# needs more cash at the trade bar than the account holds, and the simulator's
# no-leverage guard fires - correctly. 0.80 leaves room for the drift in the
# seeded series. The interaction is worth a product decision, not a test
# workaround, and it is recorded as such.
CAPITAL_FRACTION = 0.80
SEED = 42
WORKER_ID = "e2e-worker"
POLL_INTERVAL = 0.01
HEARTBEAT_INTERVAL = 0.05
HEARTBEAT_TIMEOUT = 60
JOB_TIMEOUT = 600
MAX_ATTEMPTS = 1
BOLLINGER_COLUMN = "bollinger"
MOMENTUM_COLUMN = "momentum"


def _resolved(value: int | float | str) -> dict[str, Any]:
    return {"name": "unused", "value": value, "provenance": "manual"}


def _resolved_parameters() -> dict[str, Any]:
    return {
        INDICATOR_KEY_BOLLINGER_PERCENT_B: {
            "window": {"name": "window", "value": 20, "provenance": "manual"},
            "num_std": {"name": "num_std", "value": 2.0, "provenance": "default"},
        },
        INDICATOR_KEY_MOMENTUM: {
            "window": {"name": "window", "value": 10, "provenance": "manual"},
        },
        LEARNER_KEY_DECISION_TREE: {
            "leaf_size": {"name": "leaf_size", "value": 5, "provenance": "default"},
        },
        LABEL_BUILDER_KEY_FORWARD_RETURN_QUANTILE: {
            "forward_days": {"name": "forward_days", "value": 10, "provenance": "default"},
            "buy_quantile": {"name": "buy_quantile", "value": 0.67, "provenance": "default"},
            "sell_quantile": {"name": "sell_quantile", "value": 0.33, "provenance": "default"},
        },
    }


def _indicator_configs(config_ids: dict[str, int]) -> list[dict[str, Any]]:
    """A config built by hand pins explicit ids: the version insert writes
    the pin rows from them, so a document without them is not a stored
    document (S-25.2 G-1)."""
    return [
        {
            "indicator_key": INDICATOR_KEY_BOLLINGER_PERCENT_B,
            "column_name": BOLLINGER_COLUMN,
            "indicator_config_id": config_ids[INDICATOR_KEY_BOLLINGER_PERCENT_B],
        },
        {
            "indicator_key": INDICATOR_KEY_MOMENTUM,
            "column_name": MOMENTUM_COLUMN,
            "indicator_config_id": config_ids[INDICATOR_KEY_MOMENTUM],
        },
    ]


def _manual_config(config_ids: dict[str, int]) -> dict[str, Any]:
    return {
        "indicators": _indicator_configs(config_ids),
        "long_entry": {
            "node_type": "condition",
            "column": BOLLINGER_COLUMN,
            "operator": OPERATOR_KEY_CROSSES_BELOW,
            "threshold": -1.0,
        },
        "exit_rule": {
            "node_type": "condition",
            "column": BOLLINGER_COLUMN,
            "operator": OPERATOR_KEY_CROSSES_ABOVE,
            "threshold": 0.0,
        },
        "allow_short": False,
    }


def _ml_config(config_ids: dict[str, int]) -> dict[str, Any]:
    return {
        "indicators": _indicator_configs(config_ids),
        "learner_key": LEARNER_KEY_DECISION_TREE,
        "label": {
            "label_builder_key": LABEL_BUILDER_KEY_FORWARD_RETURN_QUANTILE,
            "parameter_choices": {},
        },
        "minimum_holding_days": 5,
        "allow_short": False,
    }


@pytest.fixture
def dependencies(
    session_factory: sessionmaker[Session], tmp_path: Path, clean_market_data: None
) -> Dependencies:
    settings = Settings(model_artifact_dir=tmp_path / "models")
    return build_dependencies(settings, session_factory)


@pytest.fixture
def sessions(dependencies: Dependencies, seeded_symbol: int) -> list[date]:
    _, trading_dates = seed_sessions(dependencies.bar_repository, seeded_symbol, SESSION_COUNT)
    return trading_dates


@pytest.fixture
def benchmark_bars(
    dependencies: Dependencies, migrated_engine: Engine, sessions: list[date]
) -> int:
    """The benchmark instrument needs its own bars: a run with no benchmark
    does not satisfy R-11, so the orchestrator must fail without them."""
    with migrated_engine.begin() as connection:
        exchange_id = connection.execute(
            text("SELECT id FROM exchanges WHERE key = 'NSE'")
        ).scalar_one()
        symbol_id = connection.execute(
            text(
                "INSERT INTO symbols (symbol, vendor_symbol, exchange_id, instrument_kind) "
                "VALUES ('^NSEI', '^NSEI', :exchange_id, 'index') RETURNING id"
            ),
            {"exchange_id": exchange_id},
        ).scalar_one()
    seed_sessions(dependencies.bar_repository, int(symbol_id), SESSION_COUNT)
    return int(symbol_id)


def _save_manual_strategy(
    dependencies: Dependencies,
    symbol_id: int,
    config_ids: dict[str, int],
    name: str = "e2e-manual",
) -> int:
    saved = dependencies.strategy_repository.create(
        StrategySummary(name=name, kind=STRATEGY_KIND_MANUAL, symbol_id=symbol_id),
        StrategyVersionSummary(
            config=_manual_config(config_ids),
            resolved_parameters=_resolved_parameters(),
            seed=SEED,
        ),
    )
    assert saved.current_version_id is not None
    return saved.current_version_id


def _save_ml_strategy(
    dependencies: Dependencies,
    symbol_id: int,
    sessions: list[date],
    config_ids: dict[str, int],
    name: str = "e2e-ml",
) -> int:
    saved = dependencies.strategy_repository.create(
        StrategySummary(name=name, kind=STRATEGY_KIND_ML, symbol_id=symbol_id),
        StrategyVersionSummary(
            config=_ml_config(config_ids),
            resolved_parameters=_resolved_parameters(),
            seed=SEED,
            training_start=sessions[TRAINING_START_INDEX],
            training_end=sessions[TRAINING_END_INDEX],
            validation_start=sessions[VALIDATION_START_INDEX],
            validation_end=sessions[VALIDATION_END_INDEX],
        ),
    )
    assert saved.current_version_id is not None
    return saved.current_version_id


def _worker(dependencies: Dependencies) -> JobWorker:
    return JobWorker(
        job_repository=dependencies.job_repository,
        handler_registry=dependencies.registries.job_handlers,
        job_types=dependencies.registries.job_handlers.keys(),
        poll_interval_seconds=POLL_INTERVAL,
        heartbeat_interval_seconds=HEARTBEAT_INTERVAL,
        heartbeat_timeout_seconds=HEARTBEAT_TIMEOUT,
        job_timeout_seconds=JOB_TIMEOUT,
        max_job_attempts=MAX_ATTEMPTS,
        worker_id=WORKER_ID,
    )


def test_a_manual_strategy_runs_through_the_worker_and_stores_one_run(
    dependencies: Dependencies,
    migrated_engine: Engine,
    seeded_symbol: int,
    sessions: list[date],
    benchmark_bars: int,
    active_indicator_config_ids: dict[str, int],
) -> None:
    """AC-manual-2: a saved manual strategy, a backtest job, and a run row with
    both metric blocks populated. A manual strategy has no stored periods, so
    exactly one row - the test period - is written."""
    version_id = _save_manual_strategy(dependencies, seeded_symbol, active_indicator_config_ids)
    request = BacktestRequest(
        strategy_version_id=version_id,
        start_date=sessions[TEST_START_INDEX],
        end_date=sessions[TEST_END_INDEX],
        starting_capital=STARTING_CAPITAL,
        cost_model_key=COST_MODEL_KEY_INDIA_EQUITY,
        position_sizer_parameters={"capital_fraction": ParameterChoice(value=CAPITAL_FRACTION)},
        seed=SEED,
    )
    job = dependencies.job_repository.enqueue(
        JOB_TYPE_BACKTEST, request.model_dump(mode="json"), None
    )

    assert _worker(dependencies).run_once() is True

    finished = dependencies.job_repository.get(job.id)
    assert finished.status == "succeeded", finished.error_message
    assert finished.result is not None
    assert len(finished.result["run_ids"]) == 1
    assert finished.result["periods"] == ["test"]

    with migrated_engine.connect() as connection:
        row = connection.execute(
            text(
                "SELECT period, sharpe_ratio, cumulative_return, final_value, metrics, "
                "benchmark_metrics, trade_count, total_cost FROM backtest_runs"
            )
        ).one()
        points = connection.execute(
            text("SELECT count(*) FROM backtest_equity_points")
        ).scalar_one()
    assert row.period == "test"
    assert row.metrics["sharpe_ratio"] == pytest.approx(row.sharpe_ratio)
    assert row.benchmark_metrics["cumulative_return"] is not None
    assert row.final_value > 0
    assert points > 0


def test_an_ml_version_searches_fits_and_backtests_all_three_periods(
    dependencies: Dependencies,
    migrated_engine: Engine,
    seeded_symbol: int,
    sessions: list[date],
    benchmark_bars: int,
    active_indicator_config_ids: dict[str, int],
) -> None:
    """AC-ml-2, AC-per-4 and the two-job confirmation gate of D-15 in one
    flow: a search that writes trials and no artifact, a confirmed fit that
    writes exactly one artifact, and a backtest that writes one row per
    period with the three period names."""
    version_id = _save_ml_strategy(
        dependencies, seeded_symbol, sessions, active_indicator_config_ids
    )

    # The second argument is the version's own short policy, which is what the
    # job handler reads off the version: the scoring simulator has to allow
    # the positions the strategy is configured to take.
    allow_short = dependencies.strategy_repository.get_version_view(version_id).allow_short
    search = dependencies.search_service_factory("sharpe_ratio", allow_short).run(
        version_id, RecordingProgress(), SEED
    )

    assert search.id is not None
    assert len(search.trials) == 6, "the decision-tree sweep has six candidates"
    assert sum(1 for trial in search.trials if trial.is_recommended) == 1
    assert search.recommended_trial_id is not None
    with migrated_engine.connect() as connection:
        artifacts_after_search = connection.execute(
            text("SELECT count(*) FROM trained_models")
        ).scalar_one()
    assert artifacts_after_search == 0, "a search writes no artifact (D-15)"

    fit_job = dependencies.job_repository.enqueue(
        JOB_TYPE_MODEL_FIT,
        ModelFitPayload(
            strategy_version_id=version_id,
            search_run_id=search.id,
            trial_id=search.recommended_trial_id,
        ).model_dump(mode="json"),
        None,
    )
    assert _worker(dependencies).run_once() is True
    finished_fit = dependencies.job_repository.get(fit_job.id)
    assert finished_fit.status == "succeeded", finished_fit.error_message
    assert finished_fit.result is not None
    assert finished_fit.result["selection_mode"] == "recommended"
    assert finished_fit.result["fitted_on"] == "training_and_validation"

    backtest_job = dependencies.job_repository.enqueue(
        JOB_TYPE_BACKTEST,
        BacktestRequest(
            strategy_version_id=version_id,
            start_date=sessions[TEST_START_INDEX],
            end_date=sessions[TEST_END_INDEX],
            starting_capital=STARTING_CAPITAL,
            cost_model_key=COST_MODEL_KEY_INDIA_EQUITY,
            position_sizer_parameters={"capital_fraction": ParameterChoice(value=CAPITAL_FRACTION)},
            seed=SEED,
        ).model_dump(mode="json"),
        None,
    )
    assert _worker(dependencies).run_once() is True
    finished_backtest = dependencies.job_repository.get(backtest_job.id)
    assert finished_backtest.status == "succeeded", finished_backtest.error_message
    assert finished_backtest.result is not None
    assert finished_backtest.result["periods"] == list(ORDERED_PERIODS)

    with migrated_engine.connect() as connection:
        rows = connection.execute(
            text("SELECT period, run_group_id, trained_model_id FROM backtest_runs ORDER BY period")
        ).all()
        active_artifacts = connection.execute(
            text("SELECT count(*) FROM trained_models WHERE superseded_at IS NULL")
        ).scalar_one()
    assert len(rows) == 3
    assert {row.period for row in rows} == set(ORDERED_PERIODS)
    assert len({row.run_group_id for row in rows}) == 1
    assert all(row.trained_model_id is not None for row in rows)
    assert active_artifacts == 1


def test_a_search_on_a_version_with_no_validation_period_is_refused(
    dependencies: Dependencies,
    seeded_symbol: int,
    sessions: list[date],
    active_indicator_config_ids: dict[str, int],
) -> None:
    version_id = _save_manual_strategy(
        dependencies, seeded_symbol, active_indicator_config_ids, name="e2e-no-periods"
    )
    handler = dependencies.registries.job_handlers.get("hyperparameter_search")

    with pytest.raises(Exception, match="ERR_TRAINING_NOT_APPLICABLE"):
        handler.execute(
            HyperparameterSearchPayload(strategy_version_id=version_id).model_dump(mode="json"),
            RecordingProgress(),
            UNUSED_JOB_ID,
        )


def test_backtesting_an_untrained_ml_version_is_refused_before_any_row_is_written(
    dependencies: Dependencies,
    migrated_engine: Engine,
    seeded_symbol: int,
    sessions: list[date],
    benchmark_bars: int,
    active_indicator_config_ids: dict[str, int],
) -> None:
    """AC-ml-3."""
    version_id = _save_ml_strategy(
        dependencies, seeded_symbol, sessions, active_indicator_config_ids, name="e2e-untrained"
    )
    job = dependencies.job_repository.enqueue(
        JOB_TYPE_BACKTEST,
        BacktestRequest(
            strategy_version_id=version_id,
            start_date=sessions[TEST_START_INDEX],
            end_date=sessions[TEST_END_INDEX],
            starting_capital=STARTING_CAPITAL,
            cost_model_key=COST_MODEL_KEY_INDIA_EQUITY,
            position_sizer_parameters={"capital_fraction": ParameterChoice(value=CAPITAL_FRACTION)},
            seed=SEED,
        ).model_dump(mode="json"),
        None,
    )

    _worker(dependencies).run_once()

    failed = dependencies.job_repository.get(job.id)
    assert failed.status == "failed"
    assert failed.error_code == "ERR_TRAINED_MODEL_MISSING"
    with migrated_engine.connect() as connection:
        assert connection.execute(text("SELECT count(*) FROM backtest_runs")).scalar_one() == 0


def test_a_test_window_overlapping_the_training_period_is_refused(
    dependencies: Dependencies,
    migrated_engine: Engine,
    seeded_symbol: int,
    sessions: list[date],
    benchmark_bars: int,
    active_indicator_config_ids: dict[str, int],
) -> None:
    """AC-leak-3 through the job path: the window is checked before any
    compute, so no row is written and the error names the overlap."""
    version_id = _save_ml_strategy(
        dependencies, seeded_symbol, sessions, active_indicator_config_ids, name="e2e-overlap"
    )
    job = dependencies.job_repository.enqueue(
        JOB_TYPE_BACKTEST,
        BacktestRequest(
            strategy_version_id=version_id,
            start_date=sessions[TRAINING_START_INDEX + 10],
            end_date=sessions[TEST_END_INDEX],
            starting_capital=STARTING_CAPITAL,
            cost_model_key=COST_MODEL_KEY_INDIA_EQUITY,
            position_sizer_parameters={"capital_fraction": ParameterChoice(value=CAPITAL_FRACTION)},
            seed=SEED,
        ).model_dump(mode="json"),
        None,
    )

    _worker(dependencies).run_once()

    failed = dependencies.job_repository.get(job.id)
    assert failed.status == "failed"
    assert failed.error_code == "ERR_WINDOW_OVERLAP"
    with migrated_engine.connect() as connection:
        assert connection.execute(text("SELECT count(*) FROM backtest_runs")).scalar_one() == 0
