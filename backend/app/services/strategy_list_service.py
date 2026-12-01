"""The Strategies table's rows (S-8.5, S-25.2 G-3).

Two of the columns are not stored anywhere and cannot be: "Can it run?" is a
reading of the strategy kind, the stored versions, the trained models and the
job queue together, and "pinned v2" compares a version's pinned indicator
configurations against the active ones. Both are derived here, from facts each
owner answered for, so no repository has to know what a screen prints and no
screen has to work it out from five fields.
"""

from __future__ import annotations

from app.constants.jobs import JOB_TYPE_HYPERPARAMETER_SEARCH
from app.constants.strategies import (
    INDICATOR_PIN_STATE_BEHIND_ACTIVE,
    INDICATOR_PIN_STATE_CURRENT,
    RUNNABILITY_DRAFT_ONLY,
    RUNNABILITY_NEEDS_MODEL,
    RUNNABILITY_READY,
    RUNNABILITY_SEARCHING,
)
from app.domain.strategies.strategy_kind_registry import StrategyKindRegistry
from app.models.api.strategy_aggregates import NO_VERSIONS, StrategyAggregates
from app.models.api.strategy_list_response import StrategyListResponse
from app.models.api.strategy_summary import StrategySummary
from app.repositories.job_repository import JobRepository
from app.repositories.strategy_write_repository import StrategyWriteRepository
from app.services.indicator_registry_service import IndicatorRegistryService


class StrategyListService:
    def __init__(
        self,
        strategy_repository: StrategyWriteRepository,
        job_repository: JobRepository,
        indicator_registry_service: IndicatorRegistryService,
        strategy_kind_registry: StrategyKindRegistry,
    ) -> None:
        self._strategy_repository = strategy_repository
        self._job_repository = job_repository
        self._indicator_registry_service = indicator_registry_service
        self._strategy_kind_registry = strategy_kind_registry

    def list_rows(
        self,
        limit: int,
        offset: int,
        kind: str | None = None,
        include_archived: bool = False,
    ) -> tuple[StrategyListResponse, ...]:
        summaries = self._strategy_repository.list_strategies(limit, offset, kind, include_archived)
        aggregates = self._strategy_repository.list_aggregates(
            [summary.id for summary in summaries if summary.id is not None]
        )
        searching = self._job_repository.list_unfinished_subject_ids(
            JOB_TYPE_HYPERPARAMETER_SEARCH,
            [
                row.latest_version_id
                for row in aggregates.values()
                if row.latest_version_id is not None
            ],
        )
        active_config_ids = set(
            self._indicator_registry_service.active_configuration_ids().values()
        )
        return tuple(
            self._row(
                summary,
                aggregates.get(summary.id or 0, StrategyAggregates()),
                searching,
                active_config_ids,
            )
            for summary in summaries
        )

    def count_rows(self, kind: str | None = None, include_archived: bool = False) -> int:
        return self._strategy_repository.count_strategies(kind, include_archived)

    def _row(
        self,
        summary: StrategySummary,
        aggregates: StrategyAggregates,
        searching_version_ids: set[int],
        active_config_ids: set[int],
    ) -> StrategyListResponse:
        return StrategyListResponse.from_aggregates(
            summary,
            aggregates,
            self._runnability(summary, aggregates, searching_version_ids),
            self._pin_state(aggregates, active_config_ids),
        )

    def _runnability(
        self,
        summary: StrategySummary,
        aggregates: StrategyAggregates,
        searching_version_ids: set[int],
    ) -> str:
        """Tested in the order the states are listed, because the earlier ones
        subsume the later: a strategy with no saved version cannot be short of
        a model, and a search in flight is what will produce the model it is
        short of."""
        if aggregates.version_count == NO_VERSIONS:
            return RUNNABILITY_DRAFT_ONLY
        if aggregates.latest_version_id in searching_version_ids:
            return RUNNABILITY_SEARCHING
        if (
            self._strategy_kind_registry.get(summary.kind).requires_training
            and not aggregates.has_active_model
        ):
            return RUNNABILITY_NEEDS_MODEL
        return RUNNABILITY_READY

    @staticmethod
    def _pin_state(aggregates: StrategyAggregates, active_config_ids: set[int]) -> str | None:
        """Behind as soon as one pin is not an active configuration: the table
        prints one badge for the version, and a version half of whose
        indicators have moved on is not current."""
        pinned = aggregates.pinned_indicator_config_ids
        if not pinned:
            return None
        return (
            INDICATOR_PIN_STATE_CURRENT
            if set(pinned) <= active_config_ids
            else INDICATOR_PIN_STATE_BEHIND_ACTIVE
        )
