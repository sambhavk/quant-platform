"""Strategy and version creation: AC-tune-5, AC-tune-6, AC-tune-7, AC-per-1,
AC-per-2, AC-ver-1, AC-ver-3, AC-manual-4 and AC-short-1."""

from __future__ import annotations

from datetime import date
from typing import Any

import httpx
import pytest
from sqlalchemy import Engine, text

from app.constants.errors import (
    ERR_INSUFFICIENT_PURGE,
    ERR_PARAMETER_OUT_OF_RANGE,
    ERR_RULE_TOO_DEEP,
    ERR_SHORT_NOT_ALLOWED,
    ERR_STRATEGY_NAME_TAKEN,
    ERR_STRATEGY_NOT_FOUND,
    ERR_UNKNOWN_PARAMETER,
    ERR_VALIDATION,
    ERR_VALIDATION_PERIOD_REQUIRED,
)
from app.constants.indicators import INDICATOR_KEY_BOLLINGER_PERCENT_B
from app.constants.strategies import OPERATOR_KEY_CROSSES_ABOVE, STRATEGY_KIND_ML
from tests.api.conftest import (
    BOLLINGER_COLUMN,
    SEED,
    TRAINING_END_INDEX,
    TRAINING_START_INDEX,
    VALIDATION_END_INDEX,
    VALIDATION_START_INDEX,
    manual_strategy_body,
    ml_strategy_body,
)

pytestmark = pytest.mark.integration

STRATEGIES = "/api/strategies"
UNKNOWN_ID = 9_999_999
DECLARED_BOLLINGER_PARAMETERS = 2
MAXIMUM_WINDOW = 250
OUT_OF_RANGE_WINDOW = 400
MANUAL_WINDOW = 25
TOO_DEEP_LEVELS = 6


def _strategy_count(engine: Engine) -> int:
    with engine.connect() as connection:
        return int(connection.execute(text("SELECT count(*) FROM strategies")).scalar_one())


def _version_count(engine: Engine) -> int:
    with engine.connect() as connection:
        return int(connection.execute(text("SELECT count(*) FROM strategy_versions")).scalar_one())


def _with_indicator_choices(body: dict[str, Any], choices: dict[str, Any]) -> dict[str, Any]:
    body["parameter_choices"] = {"indicators": {INDICATOR_KEY_BOLLINGER_PERCENT_B: choices}}
    return body


def _nested_rule(levels: int) -> dict[str, Any]:
    node: dict[str, Any] = {
        "node_type": "condition",
        "column": BOLLINGER_COLUMN,
        "operator": OPERATOR_KEY_CROSSES_ABOVE,
        "threshold": 0.0,
    }
    for _ in range(levels):
        node = {"node_type": "boolean", "operator": "and", "children": [node]}
    return node


async def test_a_manual_strategy_is_created_with_its_first_version(
    client: httpx.AsyncClient, seeded_symbol: int
) -> None:
    response = await client.post(STRATEGIES, json=manual_strategy_body(seeded_symbol, "first"))

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "first"
    assert body["current_version"]["version_number"] == 1
    assert body["current_version_id"] == body["current_version"]["id"]
    assert body["symbol"] == "RELIANCE"
    assert body["exchange_key"] == "NSE"


async def test_an_omitted_choice_is_resolved_from_its_catalog_default(
    client: httpx.AsyncClient, seeded_symbol: int
) -> None:
    """AC-tune-6."""
    body = _with_indicator_choices(
        manual_strategy_body(seeded_symbol, "defaults"),
        {"window": {"mode": "manual", "value": MANUAL_WINDOW}},
    )

    response = await client.post(STRATEGIES, json=body)

    assert response.status_code == 201
    resolved = response.json()["current_version"]["resolved_parameters"]
    owner = resolved[INDICATOR_KEY_BOLLINGER_PERCENT_B]
    assert owner["num_std"] == {"name": "num_std", "value": 2.0, "provenance": "default"}
    assert owner["window"] == {"name": "window", "value": MANUAL_WINDOW, "provenance": "manual"}
    assert len(owner) == DECLARED_BOLLINGER_PARAMETERS


async def test_a_value_above_its_declared_maximum_is_refused_before_any_row(
    client: httpx.AsyncClient, seeded_symbol: int, migrated_engine: Engine
) -> None:
    """AC-tune-5."""
    body = _with_indicator_choices(
        manual_strategy_body(seeded_symbol, "out-of-range"),
        {"window": {"mode": "manual", "value": OUT_OF_RANGE_WINDOW}},
    )

    response = await client.post(STRATEGIES, json=body)

    assert response.status_code == 422
    payload = response.json()
    assert payload["error_code"] == ERR_PARAMETER_OUT_OF_RANGE
    assert payload["details"] == {
        "name": "window",
        "maximum": MAXIMUM_WINDOW,
        "value": OUT_OF_RANGE_WINDOW,
    }
    assert _strategy_count(migrated_engine) == 0


async def test_an_undeclared_parameter_and_an_auto_mode_are_both_refused(
    client: httpx.AsyncClient, seeded_symbol: int, migrated_engine: Engine
) -> None:
    """AC-tune-7. The field path carries the owner mapping as well, because
    `parameter_choices` groups its owners by kind (S-8.5)."""
    undeclared = await client.post(
        STRATEGIES,
        json=_with_indicator_choices(
            manual_strategy_body(seeded_symbol, "undeclared"),
            {"lookback": {"mode": "manual", "value": 5}},
        ),
    )
    automatic = await client.post(
        STRATEGIES,
        json=_with_indicator_choices(
            manual_strategy_body(seeded_symbol, "automatic"),
            {"window": {"mode": "auto", "value": 20}},
        ),
    )

    assert undeclared.status_code == 422
    assert undeclared.json()["error_code"] == ERR_UNKNOWN_PARAMETER
    assert undeclared.json()["details"]["name"] == "lookback"
    assert automatic.status_code == 422
    assert automatic.json()["error_code"] == ERR_VALIDATION
    paths = [field["loc"] for field in automatic.json()["details"]["fields"]]
    assert any(
        path[-4:] == ["parameter_choices", INDICATOR_KEY_BOLLINGER_PERCENT_B, "window", "mode"]
        or path[-3:] == [INDICATOR_KEY_BOLLINGER_PERCENT_B, "window", "mode"]
        for path in paths
    )
    assert _strategy_count(migrated_engine) == 0


async def test_a_rule_tree_deeper_than_the_maximum_is_refused(
    client: httpx.AsyncClient, seeded_symbol: int
) -> None:
    """AC-manual-4."""
    body = manual_strategy_body(seeded_symbol, "deep")
    body["config"]["long_entry"] = _nested_rule(TOO_DEEP_LEVELS)

    response = await client.post(STRATEGIES, json=body)

    assert response.status_code == 422
    assert response.json()["error_code"] == ERR_RULE_TOO_DEEP


async def test_a_short_entry_without_permission_is_refused(
    client: httpx.AsyncClient, seeded_symbol: int
) -> None:
    """AC-short-1."""
    body = manual_strategy_body(seeded_symbol, "shorting")
    body["config"]["short_entry"] = {
        "node_type": "condition",
        "column": BOLLINGER_COLUMN,
        "operator": OPERATOR_KEY_CROSSES_ABOVE,
        "threshold": 1.0,
    }

    response = await client.post(STRATEGIES, json=body)

    assert response.status_code == 422
    assert response.json()["error_code"] == ERR_SHORT_NOT_ALLOWED


async def test_a_duplicate_active_name_is_refused(
    client: httpx.AsyncClient, seeded_symbol: int
) -> None:
    """AC-ver-3."""
    await client.post(STRATEGIES, json=manual_strategy_body(seeded_symbol, "taken"))

    response = await client.post(STRATEGIES, json=manual_strategy_body(seeded_symbol, "taken"))

    assert response.status_code == 409
    assert response.json()["error_code"] == ERR_STRATEGY_NAME_TAKEN


async def test_a_second_version_leaves_the_first_untouched(
    client: httpx.AsyncClient, seeded_symbol: int
) -> None:
    """AC-ver-1."""
    created = (
        await client.post(STRATEGIES, json=manual_strategy_body(seeded_symbol, "versioned"))
    ).json()
    strategy_id = created["id"]
    first = created["current_version"]

    second = await client.post(
        f"{STRATEGIES}/{strategy_id}/versions",
        json={"config": manual_strategy_body(seeded_symbol, "x")["config"], "seed": SEED},
    )
    detail = (await client.get(f"{STRATEGIES}/{strategy_id}")).json()

    assert second.status_code == 201
    assert second.json()["version_number"] == 2
    assert detail["current_version_id"] == second.json()["id"]
    stored_first = next(version for version in detail["versions"] if version["id"] == first["id"])
    assert stored_first["config"] == first["config"]
    assert stored_first["version_number"] == 1


async def test_an_ml_version_with_the_exact_purge_gap_is_accepted(
    client: httpx.AsyncClient, seeded_symbol: int, sessions: list[date]
) -> None:
    """AC-per-1."""
    response = await client.post(
        STRATEGIES, json=ml_strategy_body(seeded_symbol, "purged", sessions)
    )

    assert response.status_code == 201
    version = response.json()["current_version"]
    assert version["training_start"] == sessions[TRAINING_START_INDEX].isoformat()
    assert version["training_end"] == sessions[TRAINING_END_INDEX].isoformat()
    assert version["validation_start"] == sessions[VALIDATION_START_INDEX].isoformat()
    assert version["validation_end"] == sessions[VALIDATION_END_INDEX].isoformat()

    detail = await client.get(f"{STRATEGIES}/{response.json()['id']}")
    assert detail.json()["versions"][0]["validation_start"] == version["validation_start"]


async def test_a_validation_period_short_of_the_purge_gap_is_refused(
    client: httpx.AsyncClient,
    seeded_symbol: int,
    sessions: list[date],
    migrated_engine: Engine,
) -> None:
    """AC-per-2. The row names the boundary. The status is the 409 of S-8.6
    and S-10.2 for ERR_INSUFFICIENT_PURGE; AC-per-2's 422 contradicts both
    tables, and the tables are the single source of a code's status (S-10.1).
    """
    response = await client.post(
        STRATEGIES,
        json=ml_strategy_body(
            seeded_symbol, "unpurged", sessions, validation_start_index=VALIDATION_START_INDEX - 1
        ),
    )

    assert response.status_code == 409
    body = response.json()
    assert body["error_code"] == ERR_INSUFFICIENT_PURGE
    assert body["details"]["boundary"] == "training->validation"
    assert _version_count(migrated_engine) == 0


async def test_an_ml_version_with_no_validation_period_is_refused(
    client: httpx.AsyncClient, seeded_symbol: int
) -> None:
    body = {
        "name": "no-periods",
        "kind": STRATEGY_KIND_ML,
        "symbol_id": seeded_symbol,
        "config": {
            "indicators": [
                {
                    "indicator_key": INDICATOR_KEY_BOLLINGER_PERCENT_B,
                    "column_name": BOLLINGER_COLUMN,
                    "parameter_choices": {},
                }
            ],
            "learner_key": "decision_tree",
        },
        "seed": SEED,
    }

    response = await client.post(STRATEGIES, json=body)

    assert response.status_code == 422
    assert response.json()["error_code"] == ERR_VALIDATION_PERIOD_REQUIRED


async def test_the_strategy_list_excludes_archived_strategies_unless_asked(
    client: httpx.AsyncClient, seeded_symbol: int
) -> None:
    created = (
        await client.post(STRATEGIES, json=manual_strategy_body(seeded_symbol, "archivable"))
    ).json()

    archived = await client.post(f"{STRATEGIES}/{created['id']}/archive")
    default_list = await client.get(STRATEGIES)
    with_archived = await client.get(STRATEGIES, params={"include_archived": True})
    twice = await client.post(f"{STRATEGIES}/{created['id']}/archive")

    assert archived.status_code == 200
    assert archived.json()["archived_at"] is not None
    assert default_list.json()["total"] == 0
    assert with_archived.json()["total"] == 1
    assert twice.status_code == 409


async def test_an_unknown_strategy_is_not_found(
    client: httpx.AsyncClient, clean_market_data: None
) -> None:
    response = await client.get(f"{STRATEGIES}/{UNKNOWN_ID}")

    assert response.status_code == 404
    assert response.json()["error_code"] == ERR_STRATEGY_NOT_FOUND


async def test_the_version_list_pages(client: httpx.AsyncClient, seeded_symbol: int) -> None:
    created = (
        await client.post(STRATEGIES, json=manual_strategy_body(seeded_symbol, "paged"))
    ).json()
    await client.post(
        f"{STRATEGIES}/{created['id']}/versions",
        json={"config": manual_strategy_body(seeded_symbol, "x")["config"], "seed": SEED},
    )

    response = await client.get(
        f"{STRATEGIES}/{created['id']}/versions", params={"limit": 1, "offset": 0}
    )

    body = response.json()
    assert body["total"] == 2
    assert len(body["items"]) == 1
    assert body["items"][0]["version_number"] == 2
