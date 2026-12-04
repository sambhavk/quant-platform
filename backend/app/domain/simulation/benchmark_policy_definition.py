"""One benchmark policy's catalog entry."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from app.domain.simulation.benchmark_policy import BenchmarkPolicy


@dataclass(frozen=True, slots=True)
class BenchmarkPolicyDefinition:
    key: str
    label: str
    factory: Callable[..., BenchmarkPolicy]
