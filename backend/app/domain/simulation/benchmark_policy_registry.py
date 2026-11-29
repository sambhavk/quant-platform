"""BenchmarkPolicyRegistry (S-24.15). An equal-weight-universe or monthly-
rebalanced policy is one new file plus one registration line."""

from __future__ import annotations

from app.domain.simulation.benchmark_policy_definition import BenchmarkPolicyDefinition
from app.exceptions.unknown_benchmark_policy_error import UnknownBenchmarkPolicyError


class BenchmarkPolicyRegistry:
    def __init__(self) -> None:
        self._definitions: dict[str, BenchmarkPolicyDefinition] = {}

    def register(self, definition: BenchmarkPolicyDefinition) -> None:
        self._definitions[definition.key] = definition

    def get(self, key: str) -> BenchmarkPolicyDefinition:
        try:
            return self._definitions[key]
        except KeyError:
            raise UnknownBenchmarkPolicyError(details={"benchmark_policy_key": key}) from None

    def all(self) -> tuple[BenchmarkPolicyDefinition, ...]:
        return tuple(self._definitions.values())


BENCHMARK_POLICY_REGISTRY = BenchmarkPolicyRegistry()
