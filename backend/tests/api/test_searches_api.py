"""The search and confirmed-fit endpoints: AC-hps-7, plus the search list and
detail of S-8.8."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import httpx
import pytest
from sqlalchemy import Engine, text

from app.constants.errors import (
    ERR_AMBIGUOUS_FIT_SOURCE,
    ERR_SEARCH_RUN_NOT_FOUND,
    ERR_SEARCH_RUN_VERSION_MISMATCH,
    ERR_STRATEGY_VERSION_NOT_FOUND,
    ERR_TRAINED_MODEL_MISSING,
    ERR_TRAINING_NOT_APPLICABLE,
    ERR_UNKNOWN_SEARCH_METHOD,
    ERR_WINDOW_OVERLAP,
)
from app.constants.jobs import (
    FOLLOW_ON_IDEMPOTENCY_KEY,
    JOB_TYPE_HYPERPARAMETER_SEARCH,
    JOB_TYPE_MODEL_FIT,
    PROGRESS_DETAIL_FITS_DONE,
    PROGRESS_DETAIL_FITS_TOTAL,
    PROGRESS_DETAIL_TRIALS_DONE,
    PROGRESS_DETAIL_TRIALS_TOTAL,
)
from app.constants.market import PERIOD_TEST
from app.constants.search import (
    FITTED_ON_TRAINING,
    SEARCH_KEY_NONE,
    SEARCH_KEY_Q_LEARNING_SCHEDULE,
)
from app.constants.strategies import RUNNABILITY_SEARCHING
from app.dependencies import Dependencies
from tests.api.conftest import (
    TEST_END_INDEX,
    TEST_START_INDEX,
    TRAINING_START_INDEX,
    drain_jobs,
    manual_strategy_body,
    ml_strategy_body,
)

pytestmark = pytest.mark.integration

STRATEGIES = "/api/strategies"
SEARCHES = "/api/searches"
JOBS = "/api/jobs"
UNKNOWN_ID = 9_999_999
DECISION_TREE_CANDIDATES = 6
ONE_CANDIDATE = 1


async def _ml_strategy(
    client: httpx.AsyncClient, symbol_id: int, name: str, sessions: list[date]
) -> tuple[int, int]:
    created = await client.post(STRATEGIES, json=ml_strategy_body(symbol_id, name, sessions))
    assert created.status_code == 201, created.text
    body = created.json()
    return int(body["id"]), int(body["current_version"]["id"])


@pytest.fixture
async def search_run(
    client: httpx.AsyncClient,
    dependencies: Dependencies,
    seeded_symbol: int,
    sessions: list[date],
    benchmark_bars: int,
) -> dict[str, object]:
    """One real search: the trial table a confirmation is made from."""
    strategy_id, version_id = await _ml_strategy(client, seeded_symbol, "searched", sessions)
    accepted = await client.post(
        f"{STRATEGIES}/{strategy_id}/versions/{version_id}/search", json={}
    )
    assert accepted.status_code == 202, accepted.text
    assert accepted.json()["job_type"] == JOB_TYPE_HYPERPARAMETER_SEARCH
    drain_jobs(dependencies)
    job = await client.get(f"{JOBS}/{accepted.json()['job_id']}")
    assert job.json()["status"] == "succeeded", job.json()["error_message"]
    return {
        "strategy_id": strategy_id,
        "version_id": version_id,
        "search_run_id": job.json()["result"]["search_run_id"],
    }


async def test_a_search_on_a_manual_version_is_refused(
    client: httpx.AsyncClient, seeded_symbol: int
) -> None:
    created = (
        await client.post(STRATEGIES, json=manual_strategy_body(seeded_symbol, "manual-train"))
    ).json()

    response = await client.post(
        f"{STRATEGIES}/{created['id']}/versions/{created['current_version']['id']}/search",
        json={},
    )

    assert response.status_code == 409
    assert response.json()["error_code"] == ERR_TRAINING_NOT_APPLICABLE


async def test_a_version_of_another_strategy_is_not_found(
    client: httpx.AsyncClient, seeded_symbol: int, sessions: list[date]
) -> None:
    _strategy_id, version_id = await _ml_strategy(client, seeded_symbol, "owned", sessions)
    other = (
        await client.post(STRATEGIES, json=manual_strategy_body(seeded_symbol, "the-other"))
    ).json()

    response = await client.post(
        f"{STRATEGIES}/{other['id']}/versions/{version_id}/search", json={}
    )

    assert response.status_code == 404
    assert response.json()["error_code"] == ERR_STRATEGY_VERSION_NOT_FOUND


async def test_the_search_detail_carries_every_trial(
    client: httpx.AsyncClient, search_run: dict[str, object]
) -> None:
    listed = await client.get(SEARCHES, params={"strategy_version_id": search_run["version_id"]})
    detail = await client.get(f"{SEARCHES}/{search_run['search_run_id']}")

    assert listed.json()["total"] == 1
    body = detail.json()
    assert body["candidate_count"] == DECISION_TREE_CANDIDATES
    assert len(body["trials"]) == DECISION_TREE_CANDIDATES
    assert sum(1 for trial in body["trials"] if trial["is_recommended"]) == 1
    assert body["recommended_trial_id"] in [trial["id"] for trial in body["trials"]]
    ranks = [trial["rank"] for trial in body["trials"]]
    scored = [rank for rank in ranks if rank is not None]
    assert scored == list(range(1, len(scored) + 1)), "ranked first, no gaps"
    assert ranks[: len(scored)] == scored, "a trial whose repeats all failed sorts last"
    assert all(trial["objective_mean"] is None for trial in body["trials"][len(scored) :]), (
        "an unscored trial is returned with a null mean rather than dropped"
    )
    assert body["repeat_count"] >= 1
    assert all(len(trial["objective_values"]) == body["repeat_count"] for trial in body["trials"])


async def test_an_unknown_search_run_is_not_found(
    client: httpx.AsyncClient, clean_market_data: None
) -> None:
    response = await client.get(f"{SEARCHES}/{UNKNOWN_ID}")

    assert response.status_code == 404
    assert response.json()["error_code"] == ERR_SEARCH_RUN_NOT_FOUND


async def test_an_ambiguous_fit_and_a_foreign_search_run_are_both_refused(
    client: httpx.AsyncClient,
    search_run: dict[str, object],
    seeded_symbol: int,
    sessions: list[date],
    settings_model_dir: Path,
    migrated_engine: Engine,
) -> None:
    """AC-hps-7."""
    strategy_id = search_run["strategy_id"]
    version_id = search_run["version_id"]
    detail = (await client.get(f"{SEARCHES}/{search_run['search_run_id']}")).json()
    trial_id = detail["recommended_trial_id"]
    _other_strategy_id, other_version_id = await _ml_strategy(
        client, seeded_symbol, "another-version", sessions
    )

    both = await client.post(
        f"{STRATEGIES}/{strategy_id}/versions/{version_id}/fit",
        json={
            "search_run_id": search_run["search_run_id"],
            "trial_id": trial_id,
            "hyperparameters": {"leaf_size": {"mode": "manual", "value": 5}},
            "run_test_period_after": False,
        },
    )
    foreign = await client.post(
        f"{STRATEGIES}/{_other_strategy_id}/versions/{other_version_id}/fit",
        json={
            "search_run_id": search_run["search_run_id"],
            "trial_id": trial_id,
            "run_test_period_after": False,
        },
    )

    assert both.status_code == 422
    assert both.json()["error_code"] == ERR_AMBIGUOUS_FIT_SOURCE
    assert foreign.status_code == 422
    assert foreign.json()["error_code"] == ERR_SEARCH_RUN_VERSION_MISMATCH
    with migrated_engine.connect() as connection:
        assert connection.execute(text("SELECT count(*) FROM trained_models")).scalar_one() == 0
    assert not list(settings_model_dir.glob("**/*")) or all(
        path.is_dir() for path in settings_model_dir.glob("**/*")
    )


async def test_a_fit_with_neither_source_is_refused(
    client: httpx.AsyncClient, search_run: dict[str, object]
) -> None:
    response = await client.post(
        f"{STRATEGIES}/{search_run['strategy_id']}/versions/{search_run['version_id']}/fit",
        json={"run_test_period_after": False},
    )

    assert response.status_code == 422
    assert response.json()["error_code"] == ERR_AMBIGUOUS_FIT_SOURCE


async def test_a_confirmed_trial_is_fitted_and_then_readable(
    client: httpx.AsyncClient, dependencies: Dependencies, search_run: dict[str, object]
) -> None:
    """The confirmation half of S-9.5: the model endpoint answers only once an
    artifact exists."""
    strategy_id = search_run["strategy_id"]
    version_id = search_run["version_id"]
    before = await client.get(f"{STRATEGIES}/{strategy_id}/versions/{version_id}/model")
    detail = (await client.get(f"{SEARCHES}/{search_run['search_run_id']}")).json()

    accepted = await client.post(
        f"{STRATEGIES}/{strategy_id}/versions/{version_id}/fit",
        json={
            "search_run_id": search_run["search_run_id"],
            "trial_id": detail["recommended_trial_id"],
            "run_test_period_after": False,
        },
    )
    drain_jobs(dependencies)
    job = await client.get(f"{JOBS}/{accepted.json()['job_id']}")
    after = await client.get(f"{STRATEGIES}/{strategy_id}/versions/{version_id}/model")

    assert before.status_code == 409
    assert before.json()["error_code"] == ERR_TRAINED_MODEL_MISSING
    assert accepted.status_code == 202
    assert accepted.json()["job_type"] == JOB_TYPE_MODEL_FIT
    assert job.json()["status"] == "succeeded", job.json()["error_message"]
    model = after.json()
    assert model["selection_mode"] == "recommended"
    assert model["fitted_on"] == "training_and_validation"
    assert model["artifact_sha256"]
    assert model["feature_columns"] == ["bollinger"]


async def test_the_strategies_list_reports_a_queued_search_as_searching(
    client: httpx.AsyncClient, seeded_symbol: int, sessions: list[date]
) -> None:
    """S-25.2 G-3: the job is left queued, which is what the "Can it run?"
    column reads as `searching` - the state that outranks `needs_model`,
    because the search is what will produce the model."""
    strategy_id, version_id = await _ml_strategy(client, seeded_symbol, "mid-search", sessions)

    accepted = await client.post(
        f"{STRATEGIES}/{strategy_id}/versions/{version_id}/search", json={}
    )

    assert accepted.status_code == 202
    listed = await client.get(STRATEGIES)
    row = next(item for item in listed.json()["items"] if item["id"] == strategy_id)
    assert row["runnability"] == RUNNABILITY_SEARCHING


async def test_the_none_method_runs_one_candidate_for_a_tree_family(
    client: httpx.AsyncClient,
    dependencies: Dependencies,
    seeded_symbol: int,
    sessions: list[date],
    benchmark_bars: int,
) -> None:
    """S-25.2 G-5: "None - use the learner values" is a registered member of
    the decision tree's family, not a flag the service branches on, so the
    search runs and records one trial."""
    strategy_id, version_id = await _ml_strategy(client, seeded_symbol, "no-search", sessions)

    accepted = await client.post(
        f"{STRATEGIES}/{strategy_id}/versions/{version_id}/search",
        json={"search_key": SEARCH_KEY_NONE},
    )
    drain_jobs(dependencies)

    job = await client.get(f"{JOBS}/{accepted.json()['job_id']}")
    assert job.json()["status"] == "succeeded", job.json()["error_message"]
    assert job.json()["result"]["search_key"] == SEARCH_KEY_NONE
    detail = await client.get(f"{SEARCHES}/{job.json()['result']['search_run_id']}")
    assert len(detail.json()["trials"]) == ONE_CANDIDATE


async def test_a_method_the_family_does_not_offer_is_refused_before_the_job(
    client: httpx.AsyncClient, seeded_symbol: int, sessions: list[date]
) -> None:
    strategy_id, version_id = await _ml_strategy(client, seeded_symbol, "wrong-method", sessions)

    response = await client.post(
        f"{STRATEGIES}/{strategy_id}/versions/{version_id}/search",
        json={"search_key": SEARCH_KEY_Q_LEARNING_SCHEDULE},
    )

    assert response.status_code == 404
    assert response.json()["error_code"] == ERR_UNKNOWN_SEARCH_METHOD


async def test_a_running_search_reports_its_trial_and_fit_counters(
    client: httpx.AsyncClient, dependencies: Dependencies, search_run: dict[str, object]
) -> None:
    """The counters survive into the job row, which is where the Jobs screen
    reads "trial 11 / 15 · fit 53 / 75" from (S-25.2 G-5)."""
    jobs = await client.get(JOBS, params={"job_type": JOB_TYPE_HYPERPARAMETER_SEARCH})

    detail = jobs.json()["items"][0]["progress_detail"]
    assert detail[PROGRESS_DETAIL_TRIALS_TOTAL] == DECISION_TREE_CANDIDATES
    assert detail[PROGRESS_DETAIL_TRIALS_DONE] == DECISION_TREE_CANDIDATES
    assert detail[PROGRESS_DETAIL_FITS_DONE] == detail[PROGRESS_DETAIL_FITS_TOTAL]


async def test_the_gate_fits_and_runs_the_test_period_in_one_call(
    client: httpx.AsyncClient,
    dependencies: Dependencies,
    search_run: dict[str, object],
    sessions: list[date],
) -> None:
    """S-25.2 G-5: one button, one call. The run is enqueued by the fit job
    after the artifact exists, so a failed fit leaves no backtest queued."""
    strategy_id = search_run["strategy_id"]
    version_id = search_run["version_id"]
    detail = (await client.get(f"{SEARCHES}/{search_run['search_run_id']}")).json()

    accepted = await client.post(
        f"{STRATEGIES}/{strategy_id}/versions/{version_id}/fit",
        json={
            "search_run_id": search_run["search_run_id"],
            "trial_id": detail["recommended_trial_id"],
            "fitted_on": FITTED_ON_TRAINING,
            "test_start": sessions[TEST_START_INDEX].isoformat(),
            "test_end": sessions[TEST_END_INDEX].isoformat(),
        },
    )
    drain_jobs(dependencies)

    fit_job = await client.get(f"{JOBS}/{accepted.json()['job_id']}")
    assert fit_job.json()["status"] == "succeeded", fit_job.json()["error_message"]
    assert fit_job.json()["result"]["fitted_on"] == FITTED_ON_TRAINING
    backtest_job_id = fit_job.json()["result"]["backtest_job_id"]
    assert backtest_job_id is not None
    backtest = await client.get(f"{JOBS}/{backtest_job_id}")
    assert backtest.json()["status"] == "succeeded", backtest.json()["error_message"]
    runs = await client.get("/api/runs", params={"strategy_id": strategy_id})
    assert [item["period"] for item in runs.json()["items"]] == [PERIOD_TEST]


async def test_a_fit_that_runs_nothing_afterwards_takes_no_test_window(
    client: httpx.AsyncClient, search_run: dict[str, object], sessions: list[date]
) -> None:
    """A window that would change nothing would read as if it had."""
    response = await client.post(
        f"{STRATEGIES}/{search_run['strategy_id']}/versions/{search_run['version_id']}/fit",
        json={
            "search_run_id": search_run["search_run_id"],
            "trial_id": 1,
            "run_test_period_after": False,
            "test_start": sessions[TEST_START_INDEX].isoformat(),
            "test_end": sessions[TEST_END_INDEX].isoformat(),
        },
    )

    assert response.status_code == 422
    assert response.json()["error_code"] == "ERR_VALIDATION"


async def test_a_confirmation_whose_test_window_overlaps_training_is_refused(
    client: httpx.AsyncClient, search_run: dict[str, object], sessions: list[date]
) -> None:
    """The run that follows the fit has to be legal too, or the gate fits a
    model and then fails."""
    detail = (await client.get(f"{SEARCHES}/{search_run['search_run_id']}")).json()

    response = await client.post(
        f"{STRATEGIES}/{search_run['strategy_id']}/versions/{search_run['version_id']}/fit",
        json={
            "search_run_id": search_run["search_run_id"],
            "trial_id": detail["recommended_trial_id"],
            "test_start": sessions[TRAINING_START_INDEX + 10].isoformat(),
            "test_end": sessions[TEST_END_INDEX].isoformat(),
        },
    )

    assert response.status_code == 409
    assert response.json()["error_code"] == ERR_WINDOW_OVERLAP


async def test_the_follow_on_run_is_keyed_on_the_fit_job(
    client: httpx.AsyncClient,
    dependencies: Dependencies,
    search_run: dict[str, object],
    sessions: list[date],
) -> None:
    """A worker that died mid-handler has its row requeued under the same id,
    so keying the follow-up on that id is what stops a retry queueing a second
    test-period run while the first is still live - the queue's idempotency
    key is the only thing that can tell a retry from a fresh confirmation
    (S-25.2 G-5).
    """
    detail = (await client.get(f"{SEARCHES}/{search_run['search_run_id']}")).json()
    accepted = await client.post(
        f"{STRATEGIES}/{search_run['strategy_id']}/versions/{search_run['version_id']}/fit",
        json={
            "search_run_id": search_run["search_run_id"],
            "trial_id": detail["recommended_trial_id"],
            "test_start": sessions[TEST_START_INDEX].isoformat(),
            "test_end": sessions[TEST_END_INDEX].isoformat(),
        },
    )
    fit_job_id = accepted.json()["job_id"]
    drain_jobs(dependencies)

    fit_job = await client.get(f"{JOBS}/{fit_job_id}")
    backtest_job_id = fit_job.json()["result"]["backtest_job_id"]
    stored = dependencies.job_repository.get(backtest_job_id)
    assert stored.idempotency_key == FOLLOW_ON_IDEMPOTENCY_KEY.format(job_id=fit_job_id)


async def test_a_run_of_a_trained_version_records_the_artifact_digest(
    client: httpx.AsyncClient,
    dependencies: Dependencies,
    search_run: dict[str, object],
    sessions: list[date],
) -> None:
    """S-25.2 G-7: the digest is of the artifact the run actually loaded,
    which is the difference between a run that can be explained and one that
    can only be re-run."""
    detail = (await client.get(f"{SEARCHES}/{search_run['search_run_id']}")).json()
    accepted = await client.post(
        f"{STRATEGIES}/{search_run['strategy_id']}/versions/{search_run['version_id']}/fit",
        json={
            "search_run_id": search_run["search_run_id"],
            "trial_id": detail["recommended_trial_id"],
            "test_start": sessions[TEST_START_INDEX].isoformat(),
            "test_end": sessions[TEST_END_INDEX].isoformat(),
        },
    )
    drain_jobs(dependencies)

    fit_result = (await client.get(f"{JOBS}/{accepted.json()['job_id']}")).json()["result"]
    model = await client.get(
        f"{STRATEGIES}/{search_run['strategy_id']}/versions/{search_run['version_id']}/model"
    )
    backtest = await client.get(f"{JOBS}/{fit_result['backtest_job_id']}")
    run_id = backtest.json()["result"]["run_ids"][0]
    run = await client.get(f"/api/runs/{run_id}")
    frozen = run.json()["simulation_config"]
    assert frozen["trained_model_sha256"] == model.json()["artifact_sha256"]
    assert frozen["indicator_config_ids"]
    assert frozen["impact_model_parameters"]
