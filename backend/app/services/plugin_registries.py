"""The registries that own the key space of a stored plugin column (S-24.0).

Structural rather than the composition root's own record: the consistency
check of S-15.4 depends on the registries it reads, not on the module that
builds them, which keeps `app.services` clear of the composition root and of
everything the root pulls in behind it.
"""

from __future__ import annotations

from typing import Protocol

from app.domain.learners.learner_registry import LearnerRegistry
from app.domain.metrics.metric_registry import MetricRegistry
from app.domain.search.hyperparameter_search_registry import HyperparameterSearchRegistry
from app.domain.simulation.benchmark_policy_registry import BenchmarkPolicyRegistry
from app.domain.simulation.cost_model_registry import CostModelRegistry
from app.domain.simulation.impact_model_registry import ImpactModelRegistry
from app.domain.simulation.position_sizer_registry import PositionSizerRegistry
from app.repositories.bar_repository_registry import BarRepositoryRegistry
from app.repositories.price_source_registry import PriceSourceRegistry
from app.services.job_handler_registry import JobHandlerRegistry


class PluginRegistries(Protocol):
    @property
    def learners(self) -> LearnerRegistry: ...

    @property
    def searches(self) -> HyperparameterSearchRegistry: ...

    @property
    def metrics(self) -> MetricRegistry: ...

    @property
    def cost_models(self) -> CostModelRegistry: ...

    @property
    def impact_models(self) -> ImpactModelRegistry: ...

    @property
    def position_sizers(self) -> PositionSizerRegistry: ...

    @property
    def benchmark_policies(self) -> BenchmarkPolicyRegistry: ...

    @property
    def price_sources(self) -> PriceSourceRegistry: ...

    @property
    def bar_repositories(self) -> BarRepositoryRegistry: ...

    @property
    def job_handlers(self) -> JobHandlerRegistry: ...
