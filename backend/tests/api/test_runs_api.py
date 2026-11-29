"""The run endpoints: AC-ml-3, AC-per-3, AC-leak-3, AC-leak-4, AC-ver-2,
AC-cmp-1, AC-cmp-2 and AC-exp-1."""

from __future__ import annotations

import csv
import io
from collections.abc import Iterable
from datetime import date

import httpx
import pytest
from sqlalchemy import Engine, text

from app.constants.errors import (
    ERR_INSUFFICIENT_PURGE,
    ERR_RUN_NOT_FOUND,
    ERR_TOO_MANY_RUNS,
    ERR_TRAINED_MODEL_MISSING,
    ERR_UNKNOWN_EXPORT_FORMAT,
    ERR_UNSORTABLE_METRIC,
    ERR_VALIDATION,
    ERR_WINDOW_OVERLAP,
)
from app.constants.market import PERIOD_TEST
from app.constants.simulation import MAX_COMPARISON_RUNS, METRIC_KEY_SHARPE_RATIO
from app.dependencies import Dependencies
from app.domain.export.csv_result_exporter import CsvResultExporter
from app.models.api.export_dataset import ExportDataset
from tests.api.conftest import (
    SEED,
    TEST_END_INDEX,
    TEST_START_INDEX,
    TRAINING_START_INDEX,
    VALIDATION_END_INDEX,
    drain_jobs,
    manual_strategy_body,
    ml_strategy_body,
    run_body,
)

pytestmark = pytest.mark.integration

RUNS = "/api/runs"
STRATEGIES = "/api/strategies"
UNKNOWN_ID = 9_999_999
# A window starts well after the first stored session, so the indicator
# warmup has history to read (S-6.5).
COMPARISON_WINDOWS = ((60, 130), (140, 210), (220, 290))
PURGE_TRADING_DAYS = 10
SHORT_PURGE_OFFSET = 3


async def _manual_version(client: httpx.AsyncClient, symbol_id: int, name: str) -> int:
    created = await client.post(STRATEGIES, json=manual_strategy_body(symbol_id, name))
    assert created.status_code == 201
    version_id: int = created.json()["current_version"]["id"]
    return version_id


async def _ml_version(
    client: httpx.AsyncClient, symbol_id: int, name: str, sessions: list[date]
) -> int:
    created = await client.post(STRATEGIES, json=ml_strategy_body(symbol_id, name, sessions))
    assert created.status_code == 201
    version_id: int = created.json()["current_version"]["id"]
    return version_id


async def _completed_run(
    client: httpx.AsyncClient,
    dependencies: Dependencies,
    version_id: int,
    window: tuple[date, date],
) -> int:
    accepted = await client.post(RUNS, json=run_body(version_id, window[0], window[1]))
    assert accepted.status_code == 202, accepted.text
    drain_jobs(dependencies)
    job = await client.get(f"/api/jobs/{accepted.json()['job_id']}")
    assert job.json()["status"] == "succeeded", job.json()["error_message"]
    run_ids: list[int] = job.json()["result"]["run_ids"]
    return run_ids[0]


@pytest.fixture
async def completed_runs(
    client: httpx.AsyncClient,
    dependencies: Dependencies,
    seeded_symbol: int,
    sessions: list[date],
    benchmark_bars: int,
) -> list[int]:
    """Three real runs of one manual strategy, each over its own window: the
    comparison and export cases need rows a job actually wrote."""
    version_id = await _manual_version(client, seeded_symbol, "comparable")
    return [
        await _completed_run(client, dependencies, version_id, (sessions[start], sessions[end]))
        for start, end in COMPARISON_WINDOWS
    ]


async def test_a_run_against_an_untrained_ml_version_is_refused(
    client: httpx.AsyncClient,
    seeded_symbol: int,
    sessions: list[date],
    migrated_engine: Engine,
) -> None:
    """AC-ml-3."""
    version_id = await _ml_version(client, seeded_symbol, "untrained", sessions)

    response = await client.post(
        RUNS,
        json=run_body(version_id, sessions[TEST_START_INDEX], sessions[TEST_END_INDEX]),
    )

    assert response.status_code == 409
    assert response.json()["error_code"] == ERR_TRAINED_MODEL_MISSING
    with migrated_engine.connect() as connection:
        assert connection.execute(text("SELECT count(*) FROM backtest_runs")).scalar_one() == 0


async def test_a_test_window_overlapping_the_training_period_is_refused(
    client: httpx.AsyncClient,
    seeded_symbol: int,
    sessions: list[date],
    migrated_engine: Engine,
) -> None:
    """AC-leak-3."""
    version_id = await _ml_version(client, seeded_symbol, "overlapping", sessions)

    response = await client.post(
        RUNS,
        json=run_body(version_id, sessions[TRAINING_START_INDEX + 10], sessions[TEST_END_INDEX]),
    )

    assert response.status_code == 409
    assert response.json()["error_code"] == ERR_WINDOW_OVERLAP
    with migrated_engine.connect() as connection:
        assert connection.execute(text("SELECT count(*) FROM backtest_runs")).scalar_one() == 0


async def test_a_test_window_inside_the_purge_gap_is_refused(
    client: httpx.AsyncClient,
    seeded_symbol: int,
    sessions: list[date],
    migrated_engine: Engine,
) -> None:
    """AC-leak-4 and AC-per-3: the window starts three sessions after
    validation_end, which is inside the ten-session purge. The status is the
    409 of S-8.6 and S-10.2; AC-per-3's 422 contradicts both tables."""
    version_id = await _ml_version(client, seeded_symbol, "unpurged-run", sessions)

    response = await client.post(
        RUNS,
        json=run_body(
            version_id,
            sessions[VALIDATION_END_INDEX + SHORT_PURGE_OFFSET],
            sessions[TEST_END_INDEX],
        ),
    )

    assert response.status_code == 409
    body = response.json()
    assert body["error_code"] == ERR_INSUFFICIENT_PURGE
    assert body["details"]["purge_trading_days"] == PURGE_TRADING_DAYS
    assert body["details"]["boundary"] == "validation->test"
    with migrated_engine.connect() as connection:
        assert connection.execute(text("SELECT count(*) FROM backtest_runs")).scalar_one() == 0


async def test_a_run_is_accepted_and_its_rows_are_readable(
    client: httpx.AsyncClient, completed_runs: list[int]
) -> None:
    run_id = completed_runs[0]

    detail = await client.get(f"{RUNS}/{run_id}")
    equity = await client.get(f"{RUNS}/{run_id}/equity-curve")
    trades = await client.get(f"{RUNS}/{run_id}/trades")

    assert detail.status_code == 200
    body = detail.json()
    assert body["period"] == PERIOD_TEST
    assert body["metrics"][METRIC_KEY_SHARPE_RATIO] is not None
    assert body["benchmark_metrics"][METRIC_KEY_SHARPE_RATIO] is not None
    assert body["cost_model_key"] == "india_equity"
    assert body["cost_model_config"] == {}
    assert body["seed"] == SEED
    curve = equity.json()
    assert len(curve["dates"]) == len(curve["portfolio_value"]) == len(curve["drawdown"])
    assert curve["dates"]
    assert trades.json()["total"] == body["trade_count"]


async def test_a_run_reports_the_version_it_was_run_against(
    client: httpx.AsyncClient,
    dependencies: Dependencies,
    seeded_symbol: int,
    sessions: list[date],
    benchmark_bars: int,
) -> None:
    """AC-ver-2."""
    created = (
        await client.post(STRATEGIES, json=manual_strategy_body(seeded_symbol, "two-versions"))
    ).json()
    first_version_id = created["current_version"]["id"]
    run_id = await _completed_run(
        client, dependencies, first_version_id, (sessions[60], sessions[130])
    )
    await client.post(
        f"{STRATEGIES}/{created['id']}/versions",
        json={"config": manual_strategy_body(seeded_symbol, "x")["config"], "seed": SEED},
    )

    response = await client.get(f"{RUNS}/{run_id}")

    assert response.json()["strategy_version_id"] == first_version_id
    assert response.json()["resolved_parameters"]


async def test_the_run_list_filters_and_refuses_an_unsortable_metric(
    client: httpx.AsyncClient, completed_runs: list[int]
) -> None:
    listed = await client.get(RUNS, params={"order_by": METRIC_KEY_SHARPE_RATIO})
    by_period = await client.get(RUNS, params={"period": PERIOD_TEST})
    unsortable = await client.get(RUNS, params={"order_by": "sortino_ratio"})
    bad_period = await client.get(RUNS, params={"period": "holdout"})

    assert listed.json()["total"] == len(completed_runs)
    assert by_period.json()["total"] == len(completed_runs)
    assert unsortable.status_code == 422
    assert unsortable.json()["error_code"] == ERR_UNSORTABLE_METRIC
    assert bad_period.status_code == 422
    assert bad_period.json()["error_code"] == ERR_VALIDATION


async def test_an_unknown_run_is_not_found(
    client: httpx.AsyncClient, clean_market_data: None
) -> None:
    response = await client.get(f"{RUNS}/{UNKNOWN_ID}")

    assert response.status_code == 404
    assert response.json()["error_code"] == ERR_RUN_NOT_FOUND


async def test_three_runs_are_compared_on_one_date_axis(
    client: httpx.AsyncClient, completed_runs: list[int]
) -> None:
    """AC-cmp-1."""
    response = await client.get(f"{RUNS}/compare", params={"run_ids": completed_runs})

    assert response.status_code == 200
    body = response.json()
    assert len(body["runs"]) == len(completed_runs)
    assert body["aligned_dates"]
    for series in body["series"].values():
        assert len(series) == len(body["aligned_dates"])


async def test_more_runs_than_the_comparison_limit_are_refused(
    client: httpx.AsyncClient, clean_market_data: None
) -> None:
    """AC-cmp-2."""
    response = await client.get(
        f"{RUNS}/compare",
        params={"run_ids": list(range(1, MAX_COMPARISON_RUNS + 2))},
    )

    assert response.status_code == 422
    assert response.json()["error_code"] == ERR_TOO_MANY_RUNS


async def test_fewer_than_two_runs_cannot_be_compared(
    client: httpx.AsyncClient, clean_market_data: None
) -> None:
    response = await client.get(f"{RUNS}/compare", params={"run_ids": [1]})

    assert response.status_code == 422
    assert response.json()["error_code"] == ERR_VALIDATION


async def test_the_trades_export_streams_a_header_and_one_row_per_trade(
    client: httpx.AsyncClient, completed_runs: list[int]
) -> None:
    """AC-exp-1."""
    run_id = completed_runs[0]
    trade_count = (await client.get(f"{RUNS}/{run_id}")).json()["trade_count"]

    response = await client.get(f"{RUNS}/{run_id}/export", params={"dataset": "trades"})

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert response.headers["content-disposition"].startswith("attachment")
    rows = list(csv.reader(io.StringIO(response.text)))
    assert rows[0][0] == "trade_date"
    assert len([row for row in rows[1:] if row]) == trade_count


async def test_the_other_datasets_and_an_unknown_format(
    client: httpx.AsyncClient, completed_runs: list[int]
) -> None:
    run_id = completed_runs[0]

    equity = await client.get(f"{RUNS}/{run_id}/export", params={"dataset": "equity_curve"})
    metrics = await client.get(f"{RUNS}/{run_id}/export", params={"dataset": "metrics"})
    unknown_dataset = await client.get(f"{RUNS}/{run_id}/export", params={"dataset": "positions"})
    unknown_format = await client.get(
        f"{RUNS}/{run_id}/export", params={"dataset": "metrics", "format": "parquet"}
    )

    assert equity.status_code == 200
    assert metrics.status_code == 200
    assert METRIC_KEY_SHARPE_RATIO in metrics.text
    assert unknown_dataset.status_code == 422
    assert unknown_dataset.json()["error_code"] == ERR_VALIDATION
    assert unknown_format.status_code == 422
    assert unknown_format.json()["error_code"] == ERR_UNKNOWN_EXPORT_FORMAT


def test_a_field_that_looks_like_a_formula_is_quoted() -> None:
    """AC-exp-1's guard (S-14), asserted on the exporter the endpoint
    streams: a ticker beginning with `=` cannot reach the schema, because the
    exchange adapter refuses it, so the guard is proved at its own boundary."""
    exporter = CsvResultExporter()
    dataset = ExportDataset(
        name="trades", columns=("symbol",), rows=[("=RELIANCE",), ("+1",), ("RELIANCE",)]
    )

    streamed = b"".join(_chunks(exporter.stream(dataset))).decode()

    rows = [row for row in csv.reader(io.StringIO(streamed)) if row]
    assert rows[1][0] == "'=RELIANCE"
    assert rows[2][0] == "'+1"
    assert rows[3][0] == "RELIANCE"


def _chunks(stream: Iterable[bytes]) -> Iterable[bytes]:
    return list(stream)
