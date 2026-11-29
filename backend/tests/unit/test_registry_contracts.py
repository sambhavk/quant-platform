"""AC-ext-1, the R-18 guard of S-15.4.

Every registry of S-24 is populated by one call to the composition root, and
every member is then held to the uniform rule of S-24.0: it satisfies its
abstraction, its key is a unique non-empty string, and each `ParameterSpec` it
exposes is well formed. A new implementation that forgets a field fails here
rather than at runtime, so every assertion message names the registry and the
offending member - that is what makes the failure useful.

`app/services/catalog_serializer.py` does not exist yet, so the round-trip
leg of AC-ext-1 is covered by asserting the `ParameterSpec` fields the
serializer will carry (name, kind, default, bounds, allowed values) directly.

The registries are read from `build_dependencies` rather than
`build_registries`: `job_handlers` is the one registry populated after the
others, by `register_builtin_job_handlers`, so only the fuller call gives all
sixteen registries members to check.
"""

from __future__ import annotations

from dataclasses import dataclass, fields
from typing import Any

import pytest
from sqlalchemy.orm import sessionmaker

from app.config.settings import Settings
from app.dependencies import Registries, build_dependencies
from app.domain.exchanges.exchange_adapter import ExchangeAdapter
from app.domain.export.result_exporter import ResultExporter
from app.domain.indicators.indicator_definition import IndicatorDefinition
from app.domain.indicators.parameter_spec import (
    KIND_ENUM,
    KIND_FLOAT,
    KIND_INT,
    ParameterSpec,
)
from app.domain.labeling.label_builder import LabelBuilder
from app.domain.learners.learner_definition import LearnerDefinition
from app.domain.learners.learner_serializer import LearnerSerializer
from app.domain.metrics.metric_calculator import MetricCalculator
from app.domain.search.hyperparameter_search import HyperparameterSearch
from app.domain.simulation.benchmark_policy_definition import BenchmarkPolicyDefinition
from app.domain.simulation.cost_model_definition import CostModelDefinition
from app.domain.simulation.impact_model_definition import ImpactModelDefinition
from app.domain.simulation.position_sizer_definition import PositionSizerDefinition
from app.domain.strategies.condition_operator import ConditionOperator
from app.domain.strategies.strategy_kind_definition import StrategyKindDefinition
from app.repositories.bar_repository import BarRepository
from app.repositories.price_source_repository import PriceSourceRepository
from app.services.job_handler import JobHandler

KEY_ATTRIBUTE = "key"
LEARNER_KEY_ATTRIBUTE = "learner_key"
VENDOR_KEY_ATTRIBUTE = "vendor_key"
TIMEFRAME_ATTRIBUTE = "timeframe"
JOB_TYPE_ATTRIBUTE = "job_type"
PARAMETERS_ATTRIBUTE = "parameters"
PROTOCOL_ATTRIBUTES = "__protocol_attrs__"
MINIMUM_REPEAT_COUNT = 1
ALLOWED_KINDS = (KIND_INT, KIND_FLOAT, KIND_ENUM)


@dataclass(frozen=True, slots=True)
class RegistryContract:
    """One registry of S-24 and the three things a member of it must satisfy."""

    name: str
    abstraction: type
    key_attribute: str
    members: tuple[Any, ...]

    def key_of(self, member: Any) -> str:
        return str(getattr(member, self.key_attribute))

    def describe(self, member: Any) -> str:
        return f"registry {self.name!r}, member {type(member).__name__}"


def _registries() -> Registries:
    """The real composition root, with an unbound session factory: building the
    graph touches no database, and this case asserts on the registries only."""
    return build_dependencies(Settings(), sessionmaker()).registries


def _contracts() -> tuple[RegistryContract, ...]:
    registries = _registries()
    abstractions: dict[str, tuple[type, str]] = {
        "exchanges": (ExchangeAdapter, KEY_ATTRIBUTE),
        "indicators": (IndicatorDefinition, KEY_ATTRIBUTE),
        "learners": (LearnerDefinition, KEY_ATTRIBUTE),
        "learner_serializers": (LearnerSerializer, LEARNER_KEY_ATTRIBUTE),
        "label_builders": (LabelBuilder, KEY_ATTRIBUTE),
        "operators": (ConditionOperator, KEY_ATTRIBUTE),
        "strategy_kinds": (StrategyKindDefinition, KEY_ATTRIBUTE),
        "searches": (HyperparameterSearch, LEARNER_KEY_ATTRIBUTE),
        "metrics": (MetricCalculator, KEY_ATTRIBUTE),
        "cost_models": (CostModelDefinition, KEY_ATTRIBUTE),
        "impact_models": (ImpactModelDefinition, KEY_ATTRIBUTE),
        "position_sizers": (PositionSizerDefinition, KEY_ATTRIBUTE),
        "benchmark_policies": (BenchmarkPolicyDefinition, KEY_ATTRIBUTE),
        "price_sources": (PriceSourceRepository, VENDOR_KEY_ATTRIBUTE),
        "bar_repositories": (BarRepository, TIMEFRAME_ATTRIBUTE),
        "result_exporters": (ResultExporter, KEY_ATTRIBUTE),
        "job_handlers": (JobHandler, JOB_TYPE_ATTRIBUTE),
    }
    assert {field.name for field in fields(Registries)} == set(abstractions), (
        "every registry of Registries must be listed here exactly once, so a new "
        "extension point cannot be added without a contract for it"
    )
    return tuple(
        RegistryContract(
            name=name,
            abstraction=abstraction,
            key_attribute=key_attribute,
            members=getattr(registries, name).all(),
        )
        for name, (abstraction, key_attribute) in abstractions.items()
    )


REGISTRY_CONTRACTS = _contracts()
CONTRACT_IDS = tuple(contract.name for contract in REGISTRY_CONTRACTS)
SEARCH_CONTRACT = next(contract for contract in REGISTRY_CONTRACTS if contract.name == "searches")


def _assert_satisfies_abstraction(contract: RegistryContract, member: Any) -> None:
    try:
        satisfies = isinstance(member, contract.abstraction)
    except TypeError:
        _assert_protocol_methods(contract, member)
        return
    assert satisfies, (
        f"{contract.describe(member)} does not satisfy {contract.abstraction.__name__} (S-24.0)"
    )


def _assert_protocol_methods(contract: RegistryContract, member: Any) -> None:
    """A Protocol that is not runtime-checkable cannot be used with isinstance,
    so the contract is checked the way a caller would use it: every method the
    protocol declares is present and callable."""
    declared = getattr(contract.abstraction, PROTOCOL_ATTRIBUTES, frozenset())
    assert declared, (
        f"{contract.describe(member)}: {contract.abstraction.__name__} declares no "
        "protocol members, so nothing can be checked against it"
    )
    for name in sorted(declared):
        attribute = getattr(member, name, None)
        assert attribute is not None, (
            f"{contract.describe(member)} is missing {name!r}, which "
            f"{contract.abstraction.__name__} declares"
        )
        assert callable(attribute) or not callable(getattr(contract.abstraction, name, None)), (
            f"{contract.describe(member)} exposes {name!r} but it is not callable"
        )


@pytest.mark.parametrize("contract", REGISTRY_CONTRACTS, ids=CONTRACT_IDS)
def test_every_registry_has_at_least_one_member(contract: RegistryContract) -> None:
    assert contract.members, f"registry {contract.name!r} is empty after composition"


@pytest.mark.parametrize("contract", REGISTRY_CONTRACTS, ids=CONTRACT_IDS)
def test_every_member_satisfies_its_abstraction(contract: RegistryContract) -> None:
    for member in contract.members:
        _assert_satisfies_abstraction(contract, member)


@pytest.mark.parametrize("contract", REGISTRY_CONTRACTS, ids=CONTRACT_IDS)
def test_every_key_is_a_non_empty_string_and_unique_in_its_registry(
    contract: RegistryContract,
) -> None:
    seen: dict[str, Any] = {}
    for member in contract.members:
        raw = getattr(member, contract.key_attribute)
        assert isinstance(raw, str), (
            f"{contract.describe(member)} exposes "
            f"{contract.key_attribute}={raw!r}, which is not a string"
        )
        key = contract.key_of(member)
        assert key, f"{contract.describe(member)} exposes an empty {contract.key_attribute}"
        assert key not in seen, (
            f"{contract.describe(member)} reuses the key {key!r}, already held by "
            f"{type(seen[key]).__name__}"
        )
        seen[key] = member


@pytest.mark.parametrize("contract", REGISTRY_CONTRACTS, ids=CONTRACT_IDS)
def test_every_parameter_spec_is_well_formed(contract: RegistryContract) -> None:
    for member in contract.members:
        for spec in getattr(member, PARAMETERS_ATTRIBUTE, ()):
            _assert_parameter_spec(contract, member, spec)


def _assert_parameter_spec(contract: RegistryContract, member: Any, spec: Any) -> None:
    where = f"{contract.describe(member)}, parameter {getattr(spec, 'name', spec)!r}"
    assert isinstance(spec, ParameterSpec), f"{where} is not a ParameterSpec"
    assert spec.name, f"{where} has an empty name"
    assert spec.kind in ALLOWED_KINDS, f"{where} declares the unknown kind {spec.kind!r}"
    _assert_default_matches_kind(where, spec)
    _assert_bounds_are_ordered(where, spec)
    _assert_allowed_values_match_kind(where, spec)


def _assert_default_matches_kind(where: str, spec: ParameterSpec) -> None:
    default = spec.default
    if spec.kind == KIND_INT:
        assert isinstance(default, int) and not isinstance(default, bool), (
            f"{where} is an int parameter whose default {default!r} is not an int"
        )
    elif spec.kind == KIND_FLOAT:
        assert isinstance(default, float), (
            f"{where} is a float parameter whose default {default!r} is not a float"
        )
    else:
        assert isinstance(default, str), (
            f"{where} is an enum parameter whose default {default!r} is not a string"
        )
        assert default in (spec.allowed_values or ()), (
            f"{where} defaults to {default!r}, which is not among its allowed values"
        )


def _assert_bounds_are_ordered(where: str, spec: ParameterSpec) -> None:
    if spec.minimum is not None and spec.maximum is not None:
        assert spec.minimum <= spec.maximum, (
            f"{where} declares the inverted bounds "
            f"minimum={spec.minimum!r}, maximum={spec.maximum!r}"
        )


def _assert_allowed_values_match_kind(where: str, spec: ParameterSpec) -> None:
    if spec.kind == KIND_ENUM:
        assert spec.allowed_values, f"{where} is an enum parameter with no allowed values"
        return
    assert spec.allowed_values is None, (
        f"{where} is a {spec.kind} parameter yet declares allowed values "
        f"{spec.allowed_values!r}, which only an enum may do"
    )


def test_every_search_method_repeats_at_least_once() -> None:
    """The first of the two S-24.19 obligations: a search that repeated zero
    times would record a trial with no measurement."""
    for search in SEARCH_CONTRACT.members:
        assert search.repeat_count >= MINIMUM_REPEAT_COUNT, (
            f"{SEARCH_CONTRACT.describe(search)} declares "
            f"repeat_count={search.repeat_count}, below {MINIMUM_REPEAT_COUNT}"
        )


def test_every_search_candidate_only_uses_parameters_its_family_declares() -> None:
    """The second S-24.19 obligation: a candidate key the family does not
    declare would produce a trial ModelFitService cannot validate."""
    learners = _registries().learners
    for search in SEARCH_CONTRACT.members:
        declared = {spec.name for spec in learners.get(search.learner_key).parameters}
        for candidate in search.enumerate_candidates():
            undeclared = sorted(set(candidate) - declared)
            assert not undeclared, (
                f"{SEARCH_CONTRACT.describe(search)} enumerates {undeclared}, which "
                f"the LearnerDefinition {search.learner_key!r} does not declare"
            )
