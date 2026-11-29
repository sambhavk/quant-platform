"""The single call site that populates BenchmarkPolicyRegistry (S-24.15)."""

from __future__ import annotations

from app.constants.simulation import (
    BENCHMARK_POLICY_KEY_BUY_AND_HOLD,
    BENCHMARK_POLICY_LABEL_BUY_AND_HOLD,
)
from app.domain.simulation.benchmark_policy_definition import BenchmarkPolicyDefinition
from app.domain.simulation.benchmark_policy_registry import BenchmarkPolicyRegistry
from app.domain.simulation.buy_and_hold_benchmark_policy import BuyAndHoldBenchmarkPolicy


def register_builtin_benchmark_policies(registry: BenchmarkPolicyRegistry) -> None:
    registry.register(
        BenchmarkPolicyDefinition(
            key=BENCHMARK_POLICY_KEY_BUY_AND_HOLD,
            label=BENCHMARK_POLICY_LABEL_BUY_AND_HOLD,
            factory=BuyAndHoldBenchmarkPolicy,
        )
    )
