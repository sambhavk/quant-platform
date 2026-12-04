"""The catalog surface: indicators, learners, search methods, and a metric
registered only by a test."""

from __future__ import annotations

from datetime import date

import httpx
import pytest
from fastapi import FastAPI

from app.constants.endpoints import API_PREFIX, INDICATORS, MAXIMUM_PAGE_LIMIT
from app.constants.errors import (
    ERR_DUPLICATE_PREVIEW_LAYER,
    ERR_UNKNOWN_INDICATOR_CONFIG,
    ERR_VALIDATION,
)
from app.constants.indicators import INDICATOR_KEY_BOLLINGER_PERCENT_B
from app.constants.metrics import METRIC_UNIT_RATIO
from app.constants.strategies import MINIMUM_CONFIDENCE_DEFAULT, STRATEGY_KIND_ML
from app.domain.metrics.metric_calculator import MetricCalculator
from app.domain.metrics.metric_context import MetricContext

UNKNOWN_CONFIG_ID = 9_999_999
SECOND_WINDOW = 26

pytestmark = pytest.mark.integration

CATALOG_INDICATORS = "/api/catalog/indicators"
CATALOG_LEARNERS = "/api/catalog/learners"
CATALOG_METRICS = "/api/catalog/metrics"
CATALOG_SEARCH_METHODS = "/api/catalog/search-methods"
CATALOG_EXCHANGES = "/api/catalog/exchanges"
CATALOG_TIMEFRAMES = "/api/catalog/timeframes"
CATALOG_COST_MODELS = "/api/catalog/cost-models"
CATALOG_STRATEGY_KINDS = "/api/catalog/strategy-kinds"
PREVIEW = "/api/catalog/indicators/preview"
EXPECTED_INDICATOR_COUNT = 7
EXPECTED_BOLLINGER_WINDOW_DEFAULT = 20
SORTINO_KEY = "sortino_ratio"
SORTINO_LABEL = "Sortino ratio"
SORTINO_DESCRIPTION = "Annualized excess return over the downside deviation alone."


class SortinoRatioCalculator(MetricCalculator):
    """Registered only here: a new metric reaches the catalog with no production
    change."""

    @property
    def key(self) -> str:
        return SORTINO_KEY

    @property
    def label(self) -> str:
        return SORTINO_LABEL

    @property
    def description(self) -> str:
        return SORTINO_DESCRIPTION

    @property
    def unit(self) -> str:
        return METRIC_UNIT_RATIO

    @property
    def higher_is_better(self) -> bool:
        return True

    def compute(self, context: MetricContext) -> float:
        return 0.0


def _entries(response: httpx.Response) -> dict[str, dict[str, object]]:
    return {entry["key"]: entry for entry in response.json()["items"]}


async def test_the_indicator_catalog_lists_every_indicator_with_bounded_parameters(
    client: httpx.AsyncClient,
) -> None:
    response = await client.get(CATALOG_INDICATORS)

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == EXPECTED_INDICATOR_COUNT
    for entry in body["items"]:
        for parameter in entry["parameters"]:
            assert parameter["name"]
            assert parameter["kind"]
            assert parameter["default"] is not None
            assert "minimum" in parameter
            assert "maximum" in parameter
    window = next(
        parameter
        for parameter in _entries(response)[INDICATOR_KEY_BOLLINGER_PERCENT_B]["parameters"]  # type: ignore[index]
        if parameter["name"] == "window"
    )
    assert window["default"] == EXPECTED_BOLLINGER_WINDOW_DEFAULT


async def test_the_learner_catalog_carries_its_family_metadata(client: httpx.AsyncClient) -> None:
    response = await client.get(CATALOG_LEARNERS)

    assert response.status_code == 200
    entries = _entries(response)
    assert set(entries) == {
        "linear_regression",
        "decision_tree",
        "random_forest",
        "q_learning",
    }
    assert entries["q_learning"]["extra"]["requires_discretized_features"] is True  # type: ignore[index]


async def test_the_search_method_catalog_declares_one_method_per_family(
    client: httpx.AsyncClient,
) -> None:
    methods = _entries(await client.get(CATALOG_SEARCH_METHODS))
    learners = _entries(await client.get(CATALOG_LEARNERS))

    assert {entry["extra"]["learner_key"] for entry in methods.values()} == set(learners)  # type: ignore[index]
    linear = methods["linear_regression"]["extra"]  # type: ignore[index]
    assert linear["search_key"] == "none"
    assert linear["candidate_count"] == 1
    for entry in methods.values():
        extra = entry["extra"]  # type: ignore[index]
        assert extra["repeat_count"] >= 1
        declared = {
            parameter["name"]
            for parameter in learners[extra["learner_key"]]["parameters"]  # type: ignore[index]
        }
        assert set(extra["searched_hyperparameters"]) <= declared


async def test_a_metric_registered_only_in_the_test_appears_in_the_catalog(
    app: FastAPI, client: httpx.AsyncClient
) -> None:
    dependencies = app.state.dependencies
    dependencies.registries.metrics.register(SortinoRatioCalculator())

    entries = _entries(await client.get(CATALOG_METRICS))

    assert entries[SORTINO_KEY]["extra"]["higher_is_better"] is True  # type: ignore[index]
    assert entries[SORTINO_KEY]["label"] == SORTINO_LABEL
    assert entries[SORTINO_KEY]["extra"]["description"] == SORTINO_DESCRIPTION  # type: ignore[index]
    assert entries[SORTINO_KEY]["extra"]["unit"] == METRIC_UNIT_RATIO  # type: ignore[index]


async def test_the_exchange_and_timeframe_catalogs_carry_their_extra_fields(
    client: httpx.AsyncClient,
) -> None:
    exchanges = _entries(await client.get(CATALOG_EXCHANGES))
    timeframes = _entries(await client.get(CATALOG_TIMEFRAMES))

    assert exchanges["NSE"]["extra"]["currency_code"]  # type: ignore[index]
    assert exchanges["NSE"]["extra"]["trading_days_per_year"] > 0  # type: ignore[index]
    assert timeframes["1d"]["extra"]["bars_per_year"] > 0  # type: ignore[index]


async def test_the_strategy_kind_catalog_serves_the_config_defaults_the_model_applies(
    client: httpx.AsyncClient,
) -> None:
    """The one place the minimum confidence default is declared is the field on
    MLStrategyConfig, so the catalog has to publish that value and not a copy:
    asserted against the imported constant rather than a literal, because a
    literal here would be the same drift the field is meant to prevent."""
    kinds = _entries(await client.get(CATALOG_STRATEGY_KINDS))

    defaults = kinds[STRATEGY_KIND_ML]["extra"]["config_defaults"]  # type: ignore[index]

    assert defaults["minimum_confidence"] == MINIMUM_CONFIDENCE_DEFAULT  # type: ignore[index]


async def test_the_strategy_kind_catalog_omits_defaults_a_required_field_has_none_of(
    client: httpx.AsyncClient,
) -> None:
    kinds = _entries(await client.get(CATALOG_STRATEGY_KINDS))

    defaults = kinds[STRATEGY_KIND_ML]["extra"]["config_defaults"]  # type: ignore[index]

    assert "learner_key" not in defaults
    assert "indicators" not in defaults


async def test_the_cost_model_catalog_filters_by_exchange(client: httpx.AsyncClient) -> None:
    listed = _entries(await client.get(CATALOG_COST_MODELS, params={"exchange": "NSE"}))
    foreign = await client.get(CATALOG_COST_MODELS, params={"exchange": "NOWHERE"})

    assert listed
    assert foreign.json()["total"] == 0


async def test_a_limit_above_the_maximum_is_refused(client: httpx.AsyncClient) -> None:
    response = await client.get(CATALOG_INDICATORS, params={"limit": MAXIMUM_PAGE_LIMIT + 1})

    assert response.status_code == 422
    assert response.json()["error_code"] == ERR_VALIDATION


async def test_a_preview_naming_an_unknown_configuration_is_refused(
    client: httpx.AsyncClient, sessions: list[date]
) -> None:
    """A preview draws stored configurations, so an id that resolves to no row
    is the failure, not a parameter out of bounds: bounds are enforced where a
    configuration is saved."""
    response = await client.post(
        PREVIEW,
        json={
            "symbol": "RELIANCE",
            "start_date": sessions[100].isoformat(),
            "end_date": sessions[200].isoformat(),
            "indicator_config_ids": [UNKNOWN_CONFIG_ID],
        },
    )

    assert response.status_code == 404
    assert response.json()["error_code"] == ERR_UNKNOWN_INDICATOR_CONFIG


async def test_a_preview_of_the_active_configuration_returns_the_frame(
    client: httpx.AsyncClient,
    sessions: list[date],
    active_indicator_config_ids: dict[str, int],
) -> None:
    response = await client.post(
        PREVIEW,
        json={
            "symbol": "RELIANCE",
            "start_date": sessions[100].isoformat(),
            "end_date": sessions[200].isoformat(),
            "indicator_config_ids": [
                active_indicator_config_ids[INDICATOR_KEY_BOLLINGER_PERCENT_B]
            ],
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["dates"][0] == sessions[100].isoformat()
    assert len(body["columns"][INDICATOR_KEY_BOLLINGER_PERCENT_B]) == len(body["dates"])


async def test_a_preview_naming_one_configuration_twice_is_refused(
    client: httpx.AsyncClient,
    sessions: list[date],
    active_indicator_config_ids: dict[str, int],
) -> None:
    """The same configuration twice would compute one column twice and draw a
    layer on top of itself, so it is a request error, not a silent no-op."""
    config_id = active_indicator_config_ids[INDICATOR_KEY_BOLLINGER_PERCENT_B]
    response = await client.post(
        PREVIEW,
        json={
            "symbol": "RELIANCE",
            "start_date": sessions[100].isoformat(),
            "end_date": sessions[200].isoformat(),
            "indicator_config_ids": [config_id, config_id],
        },
    )

    assert response.status_code == 422
    assert response.json()["error_code"] == ERR_VALIDATION


async def test_a_preview_of_two_configurations_of_one_indicator_is_refused(
    client: httpx.AsyncClient,
    sessions: list[date],
    active_indicator_config_ids: dict[str, int],
) -> None:
    """A layer's column is named after its indicator, so two configurations of
    one indicator would collapse into a single column and drop a layer."""
    retired_id = active_indicator_config_ids[INDICATOR_KEY_BOLLINGER_PERCENT_B]
    saved = await client.post(
        f"{API_PREFIX}{INDICATORS}/{INDICATOR_KEY_BOLLINGER_PERCENT_B}/versions",
        json={"parameter_choices": {"window": {"mode": "manual", "value": SECOND_WINDOW}}},
    )
    assert saved.status_code == 201

    response = await client.post(
        PREVIEW,
        json={
            "symbol": "RELIANCE",
            "start_date": sessions[100].isoformat(),
            "end_date": sessions[200].isoformat(),
            "indicator_config_ids": [retired_id, saved.json()["id"]],
        },
    )

    assert response.status_code == 422
    assert response.json()["error_code"] == ERR_DUPLICATE_PREVIEW_LAYER
    assert response.json()["details"]["indicator_keys"] == [INDICATOR_KEY_BOLLINGER_PERCENT_B]
