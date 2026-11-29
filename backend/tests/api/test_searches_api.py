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
)
from app.constants.jobs import JOB_TYPE_HYPERPARAMETER_SEARCH, JOB_TYPE_MODEL_FIT
from app.dependencies import Dependencies
from tests.api.conftest import drain_jobs, manual_strategy_body, ml_strategy_body

pytestmark = pytest.mark.integration

STRATEGIES = "/api/strategies"
SEARCHES = "/api/searches"
JOBS = "/api/jobs"
UNKNOWN_ID = 9_999_999
DECISION_TREE_CANDIDATES = 6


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
        },
    )
    foreign = await client.post(
        f"{STRATEGIES}/{_other_strategy_id}/versions/{other_version_id}/fit",
        json={"search_run_id": search_run["search_run_id"], "trial_id": trial_id},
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
        json={},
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
