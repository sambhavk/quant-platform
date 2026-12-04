"""API-level fixtures: the real application over the real Postgres.

Nothing is mocked. The app is built by the production factory with the test
session factory, so every request travels the same graph `build_dependencies`
composes in production.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Iterator
from datetime import date
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.config.settings import Settings
from app.constants.indicators import INDICATOR_KEY_BOLLINGER_PERCENT_B
from app.constants.jobs import JOB_TYPE_BACKTEST
from app.constants.labeling import LABEL_BUILDER_KEY_FORWARD_RETURN_QUANTILE
from app.constants.learners import LEARNER_KEY_DECISION_TREE
from app.constants.strategies import (
    OPERATOR_KEY_CROSSES_ABOVE,
    OPERATOR_KEY_CROSSES_BELOW,
    STRATEGY_KIND_MANUAL,
    STRATEGY_KIND_ML,
)
from app.dependencies import Dependencies, build_dependencies
from app.services.job_worker import JobWorker
from tests.support.session_seeding import seed_sessions

SESSION_COUNT = 500
# The training window starts well after the first stored session, so the
# indicator warmup has history to read. Both later periods start exactly
# purge_trading_days sessions after the previous end, derived from
# the setting rather than written out: the purge has to cover the label
# horizon, so a literal here would silently stop matching it.
PURGE_TRADING_DAYS = Settings().purge_trading_days
TRAINING_START_INDEX = 60
TRAINING_END_INDEX = 200
VALIDATION_START_INDEX = TRAINING_END_INDEX + PURGE_TRADING_DAYS
VALIDATION_END_INDEX = 300
TEST_START_INDEX = VALIDATION_END_INDEX + PURGE_TRADING_DAYS
TEST_END_INDEX = 440
SEED = 42
STARTING_CAPITAL = "1000000.00"
CAPITAL_FRACTION = 0.80
BOLLINGER_COLUMN = "bollinger"
BENCHMARK_SYMBOL = "^NSEI"
WORKER_ID = "api-worker"
POLL_INTERVAL = 0.01
HEARTBEAT_INTERVAL = 0.05
HEARTBEAT_TIMEOUT = 60
JOB_TIMEOUT = 600
MAX_ATTEMPTS = 1
BASE_URL = "http://testserver"


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    """Auto-fetch off, so no assertion in this suite depends on the price
    vendor: a read that finds a span missing refuses it here, which is the
    behaviour NullBarCoverage stands for and the one the gate can rely on."""
    return Settings(model_artifact_dir=tmp_path / "models", auto_fetch_missing_bars=False)


@pytest.fixture
def settings_model_dir(settings: Settings) -> Path:
    """Where the fit service writes artifacts, so a case can assert that none
    was written."""
    return settings.model_artifact_dir


@pytest.fixture
def clean_jobs(migrated_engine: Engine) -> Iterator[None]:
    """Job rows are the test's own: the queue is not part of the market-data
    fixture, and a job left behind would be counted by the next case."""
    _truncate_jobs(migrated_engine)
    yield
    _truncate_jobs(migrated_engine)


def _truncate_jobs(engine: Engine) -> None:
    with engine.begin() as connection:
        connection.execute(text("DELETE FROM jobs"))


@pytest.fixture
def dependencies(
    settings: Settings,
    session_factory: sessionmaker[Session],
    clean_market_data: None,
    clean_jobs: None,
    clean_indicator_configs: None,
) -> Dependencies:
    return build_dependencies(settings, session_factory)


@pytest.fixture
def app(
    settings: Settings,
    session_factory: sessionmaker[Session],
    clean_market_data: None,
    clean_jobs: None,
    clean_indicator_configs: None,
) -> FastAPI:
    """app.main is imported here rather than at module scope: importing it
    builds the production application, which caches Settings from the
    environment, and the test container's URL is only in the environment once
    the database fixture has run."""
    from app.main import create_app

    return create_app(settings, session_factory)


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    """The httpx ASGI client: the real application, no network, no server."""
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url=BASE_URL, timeout=60.0
    ) as test_client:
        yield test_client


@pytest.fixture
def sessions(dependencies: Dependencies, seeded_symbol: int) -> list[date]:
    _frame, trading_dates = seed_sessions(dependencies.bar_repository, seeded_symbol, SESSION_COUNT)
    return trading_dates


@pytest.fixture
def benchmark_bars(
    dependencies: Dependencies, migrated_engine: Engine, sessions: list[date]
) -> int:
    with migrated_engine.begin() as connection:
        exchange_id = connection.execute(
            text("SELECT id FROM exchanges WHERE key = 'NSE'")
        ).scalar_one()
        symbol_id = connection.execute(
            text(
                "INSERT INTO symbols (symbol, vendor_symbol, exchange_id, instrument_kind) "
                "VALUES (:symbol, :symbol, :exchange_id, 'index') RETURNING id"
            ),
            {"symbol": BENCHMARK_SYMBOL, "exchange_id": exchange_id},
        ).scalar_one()
    seed_sessions(dependencies.bar_repository, int(symbol_id), SESSION_COUNT)
    return int(symbol_id)


def indicator_configs() -> list[dict[str, Any]]:
    """No indicator_config_id: a body that names none adopts whatever
    configuration is active at save time, which is what the builder screens
    send."""
    return [
        {
            "indicator_key": INDICATOR_KEY_BOLLINGER_PERCENT_B,
            "column_name": BOLLINGER_COLUMN,
        }
    ]


def manual_config() -> dict[str, Any]:
    return {
        "indicators": indicator_configs(),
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


def ml_config() -> dict[str, Any]:
    return {
        "indicators": indicator_configs(),
        "learner_key": LEARNER_KEY_DECISION_TREE,
        "label": {
            "label_builder_key": LABEL_BUILDER_KEY_FORWARD_RETURN_QUANTILE,
            "parameter_choices": {},
        },
        "minimum_holding_days": 5,
        "allow_short": False,
    }


def manual_strategy_body(symbol_id: int, name: str) -> dict[str, Any]:
    return {
        "name": name,
        "kind": STRATEGY_KIND_MANUAL,
        "symbol_id": symbol_id,
        "config": manual_config(),
        "seed": SEED,
    }


def ml_strategy_body(
    symbol_id: int, name: str, trading_dates: list[date], validation_start_index: int | None = None
) -> dict[str, Any]:
    return {
        "name": name,
        "kind": STRATEGY_KIND_ML,
        "symbol_id": symbol_id,
        "config": ml_config(),
        "seed": SEED,
        "training_start": trading_dates[TRAINING_START_INDEX].isoformat(),
        "training_end": trading_dates[TRAINING_END_INDEX].isoformat(),
        "validation_start": trading_dates[
            validation_start_index if validation_start_index is not None else VALIDATION_START_INDEX
        ].isoformat(),
        "validation_end": trading_dates[VALIDATION_END_INDEX].isoformat(),
    }


def run_body(version_id: int, start: date, end: date, **extra: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "strategy_version_id": version_id,
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "starting_capital": STARTING_CAPITAL,
        "cost_model_key": "india_equity",
        "seed": SEED,
        "position_sizer_parameters": {
            "capital_fraction": {"mode": "manual", "value": CAPITAL_FRACTION}
        },
    }
    body.update(extra)
    return body


def drain_jobs(dependencies: Dependencies, maximum: int = 5) -> None:
    """Run the real worker in-process until the queue is empty, so a test can
    read the rows a job wrote."""
    worker = JobWorker(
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
    for _ in range(maximum):
        if not worker.run_once():
            return


BACKTEST_JOB_TYPE = JOB_TYPE_BACKTEST
