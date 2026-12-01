"""The stored indicator registry over HTTP (S-25.2 G-1).

The parameter-bound cases live here rather than on the strategy endpoints:
AC-tune-5, AC-tune-6 and AC-tune-7 are about resolving one owner's declared
parameters, and an indicator's parameters are now set where the configuration
is saved. The strategy body no longer carries them, so refusing an
out-of-bounds window has exactly one address.

The registry seeds itself on first read, so every test here starts from seven
active configurations it never had to create.
"""

from __future__ import annotations

from typing import Any

import httpx
import pytest

from app.constants.endpoints import API_PREFIX, INDICATORS, STRATEGIES
from app.constants.errors import (
    ERR_INDICATOR_CONFIG_ACTIVE,
    ERR_INDICATOR_CONFIG_IN_USE,
    ERR_INDICATOR_CONFIG_MISMATCH,
    ERR_PARAMETER_OUT_OF_RANGE,
    ERR_UNKNOWN_INDICATOR,
    ERR_UNKNOWN_PARAMETER,
    ERR_VALIDATION,
)
from app.constants.indicators import (
    BOLLINGER_WINDOW_DEFAULT,
    INDICATOR_CONFIG_STATE_ACTIVE,
    INDICATOR_CONFIG_STATE_IN_USE,
    INDICATOR_KEY_BOLLINGER_PERCENT_B,
    INDICATOR_KEY_RELATIVE_STRENGTH_INDEX,
    MAX_INDICATOR_WINDOW,
    PLOT_AXIS_OSCILLATOR,
)
from app.constants.strategies import (
    INDICATOR_PIN_STATE_BEHIND_ACTIVE,
    INDICATOR_PIN_STATE_CURRENT,
)
from tests.api.conftest import manual_strategy_body

pytestmark = pytest.mark.integration

INDICATORS_PATH = f"{API_PREFIX}{INDICATORS}"
BOLLINGER_PATH = f"{INDICATORS_PATH}/{INDICATOR_KEY_BOLLINGER_PERCENT_B}"
BOLLINGER_VERSIONS_PATH = f"{BOLLINGER_PATH}/versions"
STRATEGIES_PATH = f"{API_PREFIX}{STRATEGIES}"
BUILT_IN_INDICATOR_COUNT = 7
DECLARED_BOLLINGER_PARAMETERS = 2
MANUAL_WINDOW = 25
OUT_OF_RANGE_WINDOW = 400
FIRST_VERSION = 1
SECOND_VERSION = 2
NO_PINS = 0
ONE_PIN = 1


def _window_choice(value: int) -> dict[str, Any]:
    return {"parameter_choices": {"window": {"mode": "manual", "value": value}}}


async def test_the_registry_seeds_every_indicator_and_reads_its_active_configuration(
    client: httpx.AsyncClient,
) -> None:
    response = await client.get(INDICATORS_PATH)

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == BUILT_IN_INDICATOR_COUNT
    bollinger = next(
        item for item in body["items"] if item["indicator_key"] == INDICATOR_KEY_BOLLINGER_PERCENT_B
    )
    assert bollinger["description"]
    assert bollinger["pinned_by_count"] == NO_PINS
    assert bollinger["active_config"]["version_number"] == FIRST_VERSION
    assert bollinger["active_config"]["state"] == INDICATOR_CONFIG_STATE_ACTIVE
    assert bollinger["active_config"]["parameters"]["window"] == BOLLINGER_WINDOW_DEFAULT
    assert bollinger["active_config"]["plot_axis"] == PLOT_AXIS_OSCILLATOR
    assert bollinger["active_config"]["warmup_bars"] == BOLLINGER_WINDOW_DEFAULT


async def test_the_detail_carries_every_declared_parameter_with_its_bounds_and_value(
    client: httpx.AsyncClient,
) -> None:
    response = await client.get(BOLLINGER_PATH)

    assert response.status_code == 200
    body = response.json()
    assert len(body["parameters"]) == DECLARED_BOLLINGER_PARAMETERS
    window = next(item for item in body["parameters"] if item["name"] == "window")
    assert window["description"]
    assert window["maximum"] == MAX_INDICATOR_WINDOW
    assert window["value"] == BOLLINGER_WINDOW_DEFAULT
    assert body["active_config"]["reading_note"]
    assert body["active_config"]["caveat_note"]


async def test_an_unknown_indicator_is_not_found(client: httpx.AsyncClient) -> None:
    response = await client.get(f"{INDICATORS_PATH}/no_such_indicator")

    assert response.status_code == 404
    assert response.json()["error_code"] == ERR_UNKNOWN_INDICATOR


async def test_saving_a_version_makes_it_active_and_leaves_the_previous_one_behind(
    client: httpx.AsyncClient,
) -> None:
    created = await client.post(BOLLINGER_VERSIONS_PATH, json=_window_choice(MANUAL_WINDOW))

    assert created.status_code == 201
    body = created.json()
    assert body["version_number"] == SECOND_VERSION
    assert body["is_active"] is True
    assert body["parameters"]["window"] == MANUAL_WINDOW
    assert body["warmup_bars"] == MANUAL_WINDOW

    versions = await client.get(BOLLINGER_VERSIONS_PATH)
    states = {item["version_number"]: item["state"] for item in versions.json()["items"]}
    assert states[SECOND_VERSION] == INDICATOR_CONFIG_STATE_ACTIVE
    assert states[FIRST_VERSION] != INDICATOR_CONFIG_STATE_ACTIVE


async def test_an_omitted_choice_is_resolved_from_its_catalog_default(
    client: httpx.AsyncClient,
) -> None:
    """AC-tune-6. A configuration holds one value per declared parameter, so a
    body naming one leaves the other at its declared default."""
    response = await client.post(BOLLINGER_VERSIONS_PATH, json=_window_choice(MANUAL_WINDOW))

    assert response.status_code == 201
    parameters = response.json()["parameters"]
    assert parameters == {"window": MANUAL_WINDOW, "num_std": 2.0}


async def test_a_value_above_its_declared_maximum_is_refused_before_any_row(
    client: httpx.AsyncClient,
) -> None:
    """AC-tune-5."""
    response = await client.post(BOLLINGER_VERSIONS_PATH, json=_window_choice(OUT_OF_RANGE_WINDOW))

    assert response.status_code == 422
    payload = response.json()
    assert payload["error_code"] == ERR_PARAMETER_OUT_OF_RANGE
    assert payload["details"] == {
        "name": "window",
        "maximum": MAX_INDICATOR_WINDOW,
        "value": OUT_OF_RANGE_WINDOW,
    }

    versions = await client.get(BOLLINGER_VERSIONS_PATH)
    assert versions.json()["total"] == FIRST_VERSION


async def test_an_undeclared_parameter_and_an_auto_mode_are_both_refused(
    client: httpx.AsyncClient,
) -> None:
    """AC-tune-7."""
    undeclared = await client.post(
        BOLLINGER_VERSIONS_PATH,
        json={"parameter_choices": {"lookback": {"mode": "manual", "value": 5}}},
    )
    automatic = await client.post(
        BOLLINGER_VERSIONS_PATH,
        json={"parameter_choices": {"window": {"mode": "auto", "value": 20}}},
    )

    assert undeclared.status_code == 422
    assert undeclared.json()["error_code"] == ERR_UNKNOWN_PARAMETER
    assert undeclared.json()["details"]["name"] == "lookback"
    assert automatic.status_code == 422
    assert automatic.json()["error_code"] == ERR_VALIDATION
    paths = [field["loc"] for field in automatic.json()["details"]["fields"]]
    assert any(path[-3:] == ["parameter_choices", "window", "mode"] for path in paths)

    versions = await client.get(BOLLINGER_VERSIONS_PATH)
    assert versions.json()["total"] == FIRST_VERSION


async def test_the_active_configuration_cannot_be_deleted(
    client: httpx.AsyncClient, active_indicator_config_ids: dict[str, int]
) -> None:
    """The fixture is what seeds the configurations: this is the one test here
    that deletes before it reads, and an empty registry would answer not found
    instead of the refusal under test."""
    assert active_indicator_config_ids[INDICATOR_KEY_BOLLINGER_PERCENT_B]

    response = await client.delete(f"{BOLLINGER_VERSIONS_PATH}/{FIRST_VERSION}")

    assert response.status_code == 409
    assert response.json()["error_code"] == ERR_INDICATOR_CONFIG_ACTIVE


async def test_a_retired_configuration_is_deletable_and_a_pinned_one_is_not(
    client: httpx.AsyncClient, seeded_symbol: int
) -> None:
    """The Versions tab's rule: nothing pinned to it means it can go, and a
    strategy version still using it means it cannot."""
    pinned = await client.post(
        f"{API_PREFIX}/strategies", json=manual_strategy_body(seeded_symbol, "pins-v1")
    )
    assert pinned.status_code == 201
    await client.post(BOLLINGER_VERSIONS_PATH, json=_window_choice(MANUAL_WINDOW))
    await client.post(BOLLINGER_VERSIONS_PATH, json=_window_choice(MANUAL_WINDOW + 1))

    in_use = await client.delete(f"{BOLLINGER_VERSIONS_PATH}/{FIRST_VERSION}")
    retired = await client.delete(f"{BOLLINGER_VERSIONS_PATH}/{SECOND_VERSION}")

    assert in_use.status_code == 409
    assert in_use.json()["error_code"] == ERR_INDICATOR_CONFIG_IN_USE
    assert in_use.json()["details"]["pinned_by"] == ONE_PIN
    assert retired.status_code == 204


async def test_the_strategies_tab_names_every_version_and_whether_it_is_behind(
    client: httpx.AsyncClient, seeded_symbol: int
) -> None:
    created = await client.post(
        f"{API_PREFIX}/strategies", json=manual_strategy_body(seeded_symbol, "behind-active")
    )
    assert created.status_code == 201
    before = await client.get(f"{BOLLINGER_PATH}/strategies")
    await client.post(BOLLINGER_VERSIONS_PATH, json=_window_choice(MANUAL_WINDOW))
    after = await client.get(f"{BOLLINGER_PATH}/strategies")

    assert [item["is_behind_active"] for item in before.json()["items"]] == [False]
    usage = after.json()["items"][0]
    assert usage["is_behind_active"] is True
    assert usage["strategy_name"] == "behind-active"
    assert usage["indicator_config_version_number"] == FIRST_VERSION

    registry = await client.get(BOLLINGER_VERSIONS_PATH)
    states = {item["version_number"]: item["state"] for item in registry.json()["items"]}
    assert states[FIRST_VERSION] == INDICATOR_CONFIG_STATE_IN_USE


async def test_a_version_pinning_another_indicators_configuration_is_refused(
    client: httpx.AsyncClient,
    seeded_symbol: int,
    active_indicator_config_ids: dict[str, int],
) -> None:
    """An id names a configuration, not an indicator, so nothing in the id
    itself says which indicator it belongs to. Accepting a mismatch would
    store a version whose parameters, config document and pin row disagree."""
    body = manual_strategy_body(seeded_symbol, "mismatched-pin")
    body["config"]["indicators"][0]["indicator_config_id"] = active_indicator_config_ids[
        INDICATOR_KEY_RELATIVE_STRENGTH_INDEX
    ]

    response = await client.post(STRATEGIES_PATH, json=body)

    assert response.status_code == 422
    assert response.json()["error_code"] == ERR_INDICATOR_CONFIG_MISMATCH
    assert response.json()["details"]["indicator_key"] == INDICATOR_KEY_BOLLINGER_PERCENT_B


async def test_the_strategies_list_reports_the_version_as_behind_active(
    client: httpx.AsyncClient, seeded_symbol: int
) -> None:
    """The same fact from the Strategies table's side (S-25.2 G-3): saving a
    new indicator configuration leaves every existing pin behind."""
    created = await client.post(
        f"{API_PREFIX}/strategies", json=manual_strategy_body(seeded_symbol, "pin-watcher")
    )
    assert created.status_code == 201
    before = await client.get(f"{API_PREFIX}/strategies")

    await client.post(BOLLINGER_VERSIONS_PATH, json=_window_choice(MANUAL_WINDOW))

    after = await client.get(f"{API_PREFIX}/strategies")
    assert _pin_state(before, "pin-watcher") == INDICATOR_PIN_STATE_CURRENT
    assert _pin_state(after, "pin-watcher") == INDICATOR_PIN_STATE_BEHIND_ACTIVE


def _pin_state(response: httpx.Response, strategy_name: str) -> str:
    row = next(item for item in response.json()["items"] if item["name"] == strategy_name)
    state: str = row["indicator_pin_state"]
    return state
