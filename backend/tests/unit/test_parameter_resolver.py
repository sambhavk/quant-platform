"""S-6.8. registry_lookup is a plain callable returning the fixture owner's
ParameterSpec tuple, so nothing needs standing in for a registry (S-17)."""

from __future__ import annotations

import pytest

from app.domain.indicators.parameter_spec import (
    KIND_ENUM,
    KIND_FLOAT,
    KIND_INT,
    WARMUP_NONE,
    WARMUP_WINDOW,
    ParameterSpec,
)
from app.exceptions.invalid_parameter_value_error import InvalidParameterValueError
from app.exceptions.unknown_parameter_error import UnknownParameterError
from app.models.api.parameter_choice import ParameterChoice
from app.services.parameter_resolver import ParameterResolver

OWNER_KEY = "fixture_owner"
WINDOW_MINIMUM = 2
WINDOW_MAXIMUM = 250
WINDOW_DEFAULT = 20
NUM_STD_DEFAULT = 2.0
SMOOTHING_VALUES = ("wilder", "simple")

SPECS = (
    ParameterSpec(
        name="window",
        label="Window",
        kind=KIND_INT,
        default=WINDOW_DEFAULT,
        minimum=WINDOW_MINIMUM,
        maximum=WINDOW_MAXIMUM,
        warmup_contribution=WARMUP_WINDOW,
    ),
    ParameterSpec(
        name="num_std",
        label="Standard deviations",
        kind=KIND_FLOAT,
        default=NUM_STD_DEFAULT,
        minimum=0.5,
        maximum=5.0,
        warmup_contribution=WARMUP_NONE,
    ),
    ParameterSpec(
        name="smoothing",
        label="Smoothing",
        kind=KIND_ENUM,
        default="wilder",
        allowed_values=SMOOTHING_VALUES,
        warmup_contribution=WARMUP_NONE,
    ),
)


@pytest.fixture
def resolver() -> ParameterResolver:
    return ParameterResolver(lambda owner_key: SPECS if owner_key == OWNER_KEY else ())


def test_a_manual_value_is_kept_with_manual_provenance(resolver: ParameterResolver) -> None:
    """AC-tune-1."""
    resolved = resolver.resolve(OWNER_KEY, {"window": ParameterChoice(value=25)})

    assert resolved["window"].value == 25
    assert resolved["window"].provenance == "manual"
    assert resolved["window"].name == "window"


def test_every_declared_parameter_appears_even_with_no_choice(
    resolver: ParameterResolver,
) -> None:
    """AC-tune-6's unit half: a complete record is what makes a saved version
    immune to a later change of catalog default (R-9)."""
    resolved = resolver.resolve(OWNER_KEY, {})

    assert set(resolved) == {spec.name for spec in SPECS}
    assert resolved["num_std"].value == NUM_STD_DEFAULT
    assert resolved["num_std"].provenance == "default"
    assert resolved["smoothing"].value == "wilder"


def test_a_value_above_the_maximum_is_rejected_naming_the_bound(
    resolver: ParameterResolver,
) -> None:
    """AC-tune-5's unit half."""
    with pytest.raises(InvalidParameterValueError) as raised:
        resolver.resolve(OWNER_KEY, {"window": ParameterChoice(value=400)})

    assert raised.value.error_code == "ERR_PARAMETER_OUT_OF_RANGE"
    assert raised.value.http_status == 422
    assert raised.value.details == {"name": "window", "value": 400, "maximum": WINDOW_MAXIMUM}


def test_a_value_below_the_minimum_is_rejected(resolver: ParameterResolver) -> None:
    with pytest.raises(InvalidParameterValueError) as raised:
        resolver.resolve(OWNER_KEY, {"window": ParameterChoice(value=1)})

    assert raised.value.details == {"name": "window", "value": 1, "minimum": WINDOW_MINIMUM}


def test_a_float_for_an_int_parameter_is_rejected(resolver: ParameterResolver) -> None:
    with pytest.raises(InvalidParameterValueError) as raised:
        resolver.resolve(OWNER_KEY, {"window": ParameterChoice(value=20.5)})

    assert raised.value.details["kind"] == "int"


def test_a_whole_float_for_an_int_parameter_is_accepted_as_an_int(
    resolver: ParameterResolver,
) -> None:
    resolved = resolver.resolve(OWNER_KEY, {"window": ParameterChoice(value=20.0)})

    assert resolved["window"].value == 20
    assert isinstance(resolved["window"].value, int)


def test_a_string_for_a_numeric_parameter_is_rejected(resolver: ParameterResolver) -> None:
    with pytest.raises(InvalidParameterValueError):
        resolver.resolve(OWNER_KEY, {"num_std": ParameterChoice(value="two")})


def test_an_unlisted_enum_value_is_rejected_with_the_allowed_list(
    resolver: ParameterResolver,
) -> None:
    with pytest.raises(InvalidParameterValueError) as raised:
        resolver.resolve(OWNER_KEY, {"smoothing": ParameterChoice(value="kaufman")})

    assert raised.value.details["allowed_values"] == list(SMOOTHING_VALUES)


def test_a_choice_the_owner_does_not_declare_is_rejected(resolver: ParameterResolver) -> None:
    """AC-tune-7's unit half: a stale frontend must not contribute a value
    nobody reads."""
    with pytest.raises(UnknownParameterError) as raised:
        resolver.resolve(OWNER_KEY, {"lookback": ParameterChoice(value=5)})

    assert raised.value.error_code == "ERR_UNKNOWN_PARAMETER"
    assert raised.value.details["name"] == "lookback"
    assert "window" in raised.value.details["declared_parameters"]


def test_mode_auto_is_a_schema_rejection_not_a_branch() -> None:
    """AC-tune-7's second half at the model boundary: objective-based
    optimization is deferred, so "auto" is not a value this schema accepts
    (D-6, S-6.8d)."""
    with pytest.raises(Exception, match="mode"):
        ParameterChoice(mode="auto", value=20)  # type: ignore[arg-type]


def test_an_unknown_field_in_a_choice_is_rejected() -> None:
    with pytest.raises(Exception, match="extra"):
        ParameterChoice(value=20, objective="sharpe_ratio")  # type: ignore[call-arg]
