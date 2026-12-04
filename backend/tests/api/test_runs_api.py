"""The run endpoints: the refusals that guard a run, the version a run
reports, the comparison axes, and the trade export."""

from __future__ import annotations

import csv
import io
from collections.abc import Iterable
from datetime import date
from typing import Any

import httpx
import pytest
from sqlalchemy import Engine, text

from app.config.settings import Settings
from app.constants.errors import (
    ERR_INSUFFICIENT_PURGE,
    ERR_PERIOD_NOT_APPLICABLE,
    ERR_RANGE_NOT_APPLICABLE,
    ERR_RANGE_REQUIRED,
    ERR_RUN_NOT_FOUND,
    ERR_TOO_MANY_RUNS,
    ERR_TRAINED_MODEL_MISSING,
    ERR_UNKNOWN_EXPORT_FORMAT,
    ERR_UNSORTABLE_METRIC,
    ERR_VALIDATION,
    ERR_WINDOW_OVERLAP,
)
from app.constants.indicators import INDICATOR_KEY_BOLLINGER_PERCENT_B
from app.constants.market import PERIOD_TEST, PERIOD_TRAINING, PERIOD_VALIDATION
from app.constants.simulation import (
    COMPARISON_ALIGN_DATE,
    COMPARISON_ALIGN_SESSION_ORDINAL,
    COMPARISON_NORMALIZE_INDEX_100,
    COMPARISON_NORMALIZE_NONE,
    DEFAULT_ROUND_LOT,
    EXECUTION_DELAY_DAYS,
    IMPACT_MODEL_KEY_PROPORTIONAL,
    INDEX_BASE,
    MAX_COMPARISON_RUNS,
    METRIC_KEY_SHARPE_RATIO,
)
from app.dependencies import Dependencies
from app.domain.export.csv_result_exporter import CsvResultExporter
from app.models.api.export_dataset import ExportDataset
from app.models.api.frozen_simulation_config import FrozenSimulationConfig
from app.services.run_comparison_builder import FIRST_ORDINAL
from tests.api.conftest import (
    CAPITAL_FRACTION,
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
from tests.conftest import SEEDED_SYMBOL

pytestmark = pytest.mark.integration

CHOSEN_ROUND_LOT = 10
TRADED_SYMBOL = SEEDED_SYMBOL
LEGACY_BENCHMARK_SYMBOL = "^NSEI"
RUNS = "/api/runs"
STRATEGIES = "/api/strategies"
UNKNOWN_ID = 9_999_999
# A window starts well after the first stored session, so the indicator
# warmup has history to read.
COMPARISON_WINDOWS = ((60, 130), (140, 210), (220, 290))
PURGE_TRADING_DAYS = Settings().purge_trading_days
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
    **extra: Any,
) -> int:
    accepted = await client.post(RUNS, json=run_body(version_id, window[0], window[1], **extra))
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
    """The window starts three sessions after validation_end, which is inside
    the ten-session purge, so the request is refused with 409."""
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
    """Comparison on the absolute-date axis the caller has to ask for, since
    session ordinals are the default."""
    response = await client.get(
        f"{RUNS}/compare",
        params={
            "run_ids": completed_runs,
            "align": COMPARISON_ALIGN_DATE,
            "normalize": COMPARISON_NORMALIZE_NONE,
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert len(body["runs"]) == len(completed_runs)
    assert body["aligned_dates"]
    assert body["aligned_ordinals"] == []
    for series in body["series"].values():
        assert len(series) == len(body["aligned_dates"])
    for series in body["benchmark_series"].values():
        assert len(series) == len(body["aligned_dates"])


async def test_runs_of_different_lengths_start_together_at_one_hundred(
    client: httpx.AsyncClient, completed_runs: list[int]
) -> None:
    """Every curve starts at 100 on its own first session, because the runs
    cover different ranges and two of them are on different tickers. That is
    the default, so the Compare screen passes nothing."""
    response = await client.get(f"{RUNS}/compare", params={"run_ids": completed_runs})

    body = response.json()
    assert body["align"] == COMPARISON_ALIGN_SESSION_ORDINAL
    assert body["normalize"] == COMPARISON_NORMALIZE_INDEX_100
    assert body["aligned_dates"] == []
    assert body["aligned_ordinals"][0] == FIRST_ORDINAL
    for series in body["series"].values():
        assert series[0] == pytest.approx(INDEX_BASE)
        assert len(series) == len(body["aligned_ordinals"])
    for series in body["benchmark_series"].values():
        assert series[0] == pytest.approx(INDEX_BASE)


@pytest.mark.parametrize(("field", "value"), [("align", "by_vibes"), ("normalize", "to_eleven")])
async def test_an_unknown_axis_or_scale_is_refused(
    client: httpx.AsyncClient, completed_runs: list[int], field: str, value: str
) -> None:
    """Both closed sets are refused the same way, naming the field and the
    values it allows."""
    response = await client.get(f"{RUNS}/compare", params={"run_ids": completed_runs, field: value})

    assert response.status_code == 422
    body = response.json()
    assert body["error_code"] == ERR_VALIDATION
    assert body["details"][field] == value


async def test_more_runs_than_the_comparison_limit_are_refused(
    client: httpx.AsyncClient, clean_market_data: None
) -> None:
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
    """The export guard, asserted on the exporter the endpoint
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


async def test_a_manual_run_naming_a_period_is_refused(
    client: httpx.AsyncClient, seeded_symbol: int, sessions: list[date]
) -> None:
    """A manual version has no split, so there is no named period
    to run and the Build screen shows a plain From/To."""
    created = await client.post(STRATEGIES, json=manual_strategy_body(seeded_symbol, "ranged"))
    version_id = created.json()["current_version"]["id"]

    response = await client.post(
        RUNS,
        json=run_body(
            version_id,
            sessions[TEST_START_INDEX],
            sessions[TEST_END_INDEX],
            periods=[PERIOD_TRAINING],
        ),
    )

    assert response.status_code == 422
    assert response.json()["error_code"] == ERR_PERIOD_NOT_APPLICABLE


async def test_a_run_with_neither_a_range_nor_a_period_is_refused(
    client: httpx.AsyncClient, seeded_symbol: int
) -> None:
    created = await client.post(STRATEGIES, json=manual_strategy_body(seeded_symbol, "dateless"))
    version_id = created.json()["current_version"]["id"]

    response = await client.post(
        RUNS,
        json={
            "strategy_version_id": version_id,
            "starting_capital": "1000000",
            "cost_model_key": "india_equity",
            "seed": SEED,
        },
    )

    assert response.status_code == 422
    assert response.json()["error_code"] == ERR_RANGE_REQUIRED


async def test_an_ml_run_over_stored_periods_only_refuses_a_range(
    client: httpx.AsyncClient, seeded_symbol: int, sessions: list[date]
) -> None:
    """The range is the test window and nothing else: a run of the training
    and validation periods takes its dates from the version."""
    version_id = await _ml_version(client, seeded_symbol, "stored-only", sessions)

    response = await client.post(
        RUNS,
        json=run_body(
            version_id,
            sessions[TEST_START_INDEX],
            sessions[TEST_END_INDEX],
            periods=[PERIOD_TRAINING, PERIOD_VALIDATION],
        ),
    )

    assert response.status_code == 422
    assert response.json()["error_code"] == ERR_RANGE_NOT_APPLICABLE


async def test_a_repeated_period_is_refused_as_a_validation_error(
    client: httpx.AsyncClient, seeded_symbol: int, sessions: list[date]
) -> None:
    version_id = await _ml_version(client, seeded_symbol, "repeated", sessions)

    response = await client.post(
        RUNS,
        json=run_body(
            version_id,
            sessions[TEST_START_INDEX],
            sessions[TEST_END_INDEX],
            periods=[PERIOD_TEST, PERIOD_TEST],
        ),
    )

    assert response.status_code == 422
    assert response.json()["error_code"] == ERR_VALIDATION


async def test_the_run_list_names_the_strategy_and_the_ticker(
    client: httpx.AsyncClient, completed_runs: list[int]
) -> None:
    """The Runs list and the run header print names, so the rows
    carry them instead of a version id the screen would have to resolve."""
    listed = await client.get(RUNS)

    row = next(item for item in listed.json()["items"] if item["id"] == completed_runs[0])
    assert row["strategy_id"] is not None
    assert row["strategy_name"]
    assert row["strategy_kind"]
    assert row["version_number"] == 1
    assert row["symbol"] == "RELIANCE"
    detail = await client.get(f"{RUNS}/{completed_runs[0]}")
    assert detail.json()["strategy_name"] == row["strategy_name"]


async def test_the_run_list_total_counts_only_the_filtered_strategys_runs(
    client: httpx.AsyncClient,
    dependencies: Dependencies,
    seeded_symbol: int,
    sessions: list[date],
    benchmark_bars: int,
    completed_runs: list[int],
) -> None:
    """The count has to join the versions the filter reads, or it multiplies
    the total by the strategy's version count."""
    other_version = await _manual_version(client, seeded_symbol, "other-strategy")
    await client.post(
        f"{STRATEGIES}/{(await client.get(f'{RUNS}/{completed_runs[0]}')).json()['strategy_id']}"
        "/versions",
        json={"config": manual_strategy_body(seeded_symbol, "x")["config"], "seed": SEED},
    )
    await _completed_run(client, dependencies, other_version, (sessions[60], sessions[130]))
    first_strategy_id = (await client.get(f"{RUNS}/{completed_runs[0]}")).json()["strategy_id"]

    filtered = await client.get(RUNS, params={"strategy_id": first_strategy_id})

    body = filtered.json()
    assert body["total"] == len(completed_runs)
    assert len(body["items"]) == len(completed_runs)


async def test_the_strategies_list_reports_the_runs_and_the_best_test_sharpe(
    client: httpx.AsyncClient, completed_runs: list[int]
) -> None:
    """The decision that `best_sharpe` is the best test-period
    Sharpe: a manual strategy writes one test row per run, so the count and
    the maximum are both over those rows."""
    first = await client.get(f"{RUNS}/{completed_runs[0]}")
    strategy_id = first.json()["strategy_id"]

    listed = await client.get(STRATEGIES)

    row = next(item for item in listed.json()["items"] if item["id"] == strategy_id)
    assert row["run_count"] == len(completed_runs)
    sharpes = [
        (await client.get(f"{RUNS}/{run_id}")).json()["metrics"][METRIC_KEY_SHARPE_RATIO]
        for run_id in completed_runs
    ]
    assert row["best_sharpe"] == pytest.approx(max(sharpes))


async def test_submitting_a_run_marks_the_ticker_as_used(
    client: httpx.AsyncClient, seeded_symbol: int, sessions: list[date]
) -> None:
    """The other path that means somebody worked with the ticker."""
    version_id = await _manual_version(client, seeded_symbol, "marks-the-ticker")
    before = await client.get("/api/symbols", params={"search": "RELIANCE"})

    accepted = await client.post(RUNS, json=run_body(version_id, sessions[60], sessions[130]))

    assert accepted.status_code == 202
    after = await client.get("/api/symbols", params={"search": "RELIANCE"})
    assert before.json()["items"][0]["last_used_at"] is None
    assert after.json()["items"][0]["last_used_at"] is not None


async def test_a_run_records_what_it_was_frozen_with(
    client: httpx.AsyncClient,
    completed_runs: list[int],
    active_indicator_config_ids: dict[str, int],
) -> None:
    """The Configuration tab's "Frozen at submit time" block. A
    manual strategy loads no artifact, so the digest is null while everything
    else is recorded."""
    response = await client.get(f"{RUNS}/{completed_runs[0]}")

    frozen = response.json()["simulation_config"]
    assert frozen["round_lot"] == DEFAULT_ROUND_LOT
    assert frozen["execution_delay_sessions"] == EXECUTION_DELAY_DAYS
    assert frozen["impact_model_key"]
    assert frozen["impact_model_parameters"]
    assert frozen["benchmark_symbol"] == TRADED_SYMBOL, (
        "the benchmark is buy-and-hold of the symbol the strategy trades, not the venue's index"
    )
    assert frozen["indicator_config_ids"] == [
        active_indicator_config_ids[INDICATOR_KEY_BOLLINGER_PERCENT_B]
    ]
    assert frozen["trained_model_sha256"] is None


def test_a_stored_benchmark_symbol_reads_back_exactly_as_it_was_frozen() -> None:
    """Runs frozen before the benchmark became the traded symbol still hold the
    venue's index, and the whole point of persisting the value per run is that
    those runs stay readable: the run-detail path must echo what was stored, not
    recompute it."""
    stored = {
        "round_lot": DEFAULT_ROUND_LOT,
        "execution_delay_sessions": EXECUTION_DELAY_DAYS,
        "impact_model_key": IMPACT_MODEL_KEY_PROPORTIONAL,
        "impact_model_parameters": {},
        "benchmark_symbol": LEGACY_BENCHMARK_SYMBOL,
        "indicator_config_ids": [],
        "trained_model_sha256": None,
    }

    frozen = FrozenSimulationConfig.model_validate(stored)

    assert frozen.benchmark_symbol == LEGACY_BENCHMARK_SYMBOL
    assert frozen.model_dump()["benchmark_symbol"] == LEGACY_BENCHMARK_SYMBOL


async def test_a_non_default_round_lot_is_recorded_as_given(
    client: httpx.AsyncClient,
    dependencies: Dependencies,
    seeded_symbol: int,
    sessions: list[date],
    benchmark_bars: int,
) -> None:
    """The point of the column is that it records what ran, so a round lot the
    caller chose has to come back as that value and not as the default."""
    version_id = await _manual_version(client, seeded_symbol, "round-lot-ten")
    run_id = await _completed_run(
        client,
        dependencies,
        version_id,
        (sessions[60], sessions[130]),
        position_sizer_parameters={
            "capital_fraction": {"mode": "manual", "value": CAPITAL_FRACTION},
            "round_lot": {"mode": "manual", "value": CHOSEN_ROUND_LOT},
        },
    )

    response = await client.get(f"{RUNS}/{run_id}")

    assert response.json()["simulation_config"]["round_lot"] == CHOSEN_ROUND_LOT
