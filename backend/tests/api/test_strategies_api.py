"""Strategy and version creation: parameter bounds, period splits, version
history, and the manual and short-selling rules."""

from __future__ import annotations

from datetime import date
from typing import Any

import httpx
import pytest
from sqlalchemy import Engine, text

from app.constants.errors import (
    ERR_INSUFFICIENT_PURGE,
    ERR_RULE_TOO_DEEP,
    ERR_SHORT_NOT_ALLOWED,
    ERR_STRATEGY_NAME_TAKEN,
    ERR_STRATEGY_NOT_FOUND,
    ERR_VALIDATION_PERIOD_REQUIRED,
)
from app.constants.indicators import INDICATOR_KEY_BOLLINGER_PERCENT_B
from app.constants.labeling import LABEL_BUILDER_KEY_FORWARD_RETURN_QUANTILE
from app.constants.strategies import (
    INDICATOR_PIN_STATE_CURRENT,
    OPERATOR_KEY_CROSSES_ABOVE,
    RUNNABILITY_DRAFT_ONLY,
    RUNNABILITY_NEEDS_MODEL,
    RUNNABILITY_READY,
    STRATEGY_KIND_MANUAL,
    STRATEGY_KIND_ML,
)
from app.domain.labeling.label_horizon import PARAMETER_NAME_FORWARD_DAYS
from tests.api.conftest import (
    BOLLINGER_COLUMN,
    PURGE_TRADING_DAYS,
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
# A forward return that reaches past the shipped purge, so the windows are
# legally placed and the label still reads into the next period.
LONG_FORWARD_DAYS = 20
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


async def test_a_rule_tree_deeper_than_the_maximum_is_refused(
    client: httpx.AsyncClient, seeded_symbol: int
) -> None:
    body = manual_strategy_body(seeded_symbol, "deep")
    body["config"]["long_entry"] = _nested_rule(TOO_DEEP_LEVELS)

    response = await client.post(STRATEGIES, json=body)

    assert response.status_code == 422
    assert response.json()["error_code"] == ERR_RULE_TOO_DEEP


async def test_a_short_entry_without_permission_is_refused(
    client: httpx.AsyncClient, seeded_symbol: int
) -> None:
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
    await client.post(STRATEGIES, json=manual_strategy_body(seeded_symbol, "taken"))

    response = await client.post(STRATEGIES, json=manual_strategy_body(seeded_symbol, "taken"))

    assert response.status_code == 409
    assert response.json()["error_code"] == ERR_STRATEGY_NAME_TAKEN


async def test_a_second_version_leaves_the_first_untouched(
    client: httpx.AsyncClient, seeded_symbol: int
) -> None:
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


async def test_a_version_whose_label_out_reaches_the_purge_is_refused(
    client: httpx.AsyncClient,
    seeded_symbol: int,
    sessions: list[date],
    migrated_engine: Engine,
) -> None:
    """The windows here are exactly the ones the accepted case uses, so only
    the version's own forward return makes this illegal: a label spanning
    twenty bars entered a session later needs twenty-one clear sessions, and
    the shipped purge leaves eleven. The error names both numbers, because the
    caller has to see which of the two to change."""
    body = ml_strategy_body(seeded_symbol, "long-label", sessions)
    body["config"]["label"] = {
        "label_builder_key": LABEL_BUILDER_KEY_FORWARD_RETURN_QUANTILE,
        "parameter_choices": {
            PARAMETER_NAME_FORWARD_DAYS: {"mode": "manual", "value": LONG_FORWARD_DAYS}
        },
    }

    response = await client.post(STRATEGIES, json=body)

    assert response.status_code == 409
    details = response.json()["details"]
    assert response.json()["error_code"] == ERR_INSUFFICIENT_PURGE
    assert details["reason"] == "purge_shorter_than_label_horizon"
    assert details["forward_days"] == LONG_FORWARD_DAYS
    assert details["purge_trading_days"] == PURGE_TRADING_DAYS
    assert details["label_horizon_trading_days"] > PURGE_TRADING_DAYS
    assert _version_count(migrated_engine) == 0


async def test_a_validation_period_short_of_the_purge_gap_is_refused(
    client: httpx.AsyncClient,
    seeded_symbol: int,
    sessions: list[date],
    migrated_engine: Engine,
) -> None:
    """The row names the boundary, and ERR_INSUFFICIENT_PURGE answers 409:
    the error-code tables are the single source of a code's status.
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


async def test_a_strategy_created_without_a_config_is_a_draft(
    client: httpx.AsyncClient, seeded_symbol: int
) -> None:
    """The strategy row exists with no version, which is what
    the Strategies table shows as `draft_only`."""
    created = await client.post(
        STRATEGIES,
        json={
            "name": "no-version-yet",
            "kind": STRATEGY_KIND_MANUAL,
            "symbol_id": seeded_symbol,
        },
    )

    assert created.status_code == 201
    assert created.json()["current_version"] is None
    listed = await client.get(STRATEGIES)
    row = next(item for item in listed.json()["items"] if item["name"] == "no-version-yet")
    assert row["version_count"] == 0
    assert row["runnability"] == RUNNABILITY_DRAFT_ONLY
    assert row["latest_version_number"] is None
    assert row["indicator_pin_state"] is None


async def test_the_list_reports_a_manual_strategy_as_ready(
    client: httpx.AsyncClient, seeded_symbol: int
) -> None:
    """A manual strategy needs no model, so a saved version is all
    it takes, and its pinned indicator configurations are the active ones."""
    created = await client.post(STRATEGIES, json=manual_strategy_body(seeded_symbol, "ready-now"))
    assert created.status_code == 201

    listed = await client.get(STRATEGIES)

    row = next(item for item in listed.json()["items"] if item["name"] == "ready-now")
    assert row["version_count"] == 1
    assert row["latest_version_number"] == 1
    assert row["runnability"] == RUNNABILITY_READY
    assert row["indicator_pin_state"] == INDICATOR_PIN_STATE_CURRENT
    assert row["run_count"] == 0
    assert row["best_sharpe"] is None
    assert row["changed_at"] is not None
    assert row["learner_key"] is None


async def test_the_list_reports_an_untrained_ml_strategy_as_needing_a_model(
    client: httpx.AsyncClient, seeded_symbol: int, sessions: list[date]
) -> None:
    created = await client.post(
        STRATEGIES, json=ml_strategy_body(seeded_symbol, "untrained-ml", sessions)
    )
    assert created.status_code == 201

    listed = await client.get(STRATEGIES, params={"kind": STRATEGY_KIND_ML})

    row = next(item for item in listed.json()["items"] if item["name"] == "untrained-ml")
    assert row["runnability"] == RUNNABILITY_NEEDS_MODEL
    assert row["learner_key"] is not None


async def test_a_draft_body_carrying_version_fields_is_refused(
    client: httpx.AsyncClient, seeded_symbol: int
) -> None:
    """A seed with no config would be accepted and then dropped, and the
    caller would believe it had saved a version."""
    response = await client.post(
        STRATEGIES,
        json={
            "name": "seed-without-config",
            "kind": STRATEGY_KIND_MANUAL,
            "symbol_id": seeded_symbol,
            "seed": SEED,
        },
    )

    assert response.status_code == 422
    assert response.json()["error_code"] == "ERR_VALIDATION"


async def test_a_draft_of_an_unknown_kind_is_refused(
    client: httpx.AsyncClient, seeded_symbol: int
) -> None:
    """With no config there is nothing for the assembler to validate the kind
    through, so the kind is asked of the registry directly: without that the
    table CHECK answers with a 500."""
    response = await client.post(
        STRATEGIES,
        json={"name": "bogus-kind", "kind": "bogus", "symbol_id": seeded_symbol},
    )

    assert response.status_code == 422
    assert response.json()["error_code"] == "ERR_UNKNOWN_STRATEGY_KIND"
