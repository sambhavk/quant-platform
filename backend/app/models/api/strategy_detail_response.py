"""One strategy with its versions (S-8.5)."""

from __future__ import annotations

from app.models.api.strategy_response import StrategyResponse
from app.models.api.strategy_summary import StrategySummary
from app.models.api.strategy_version_response import StrategyVersionResponse


class StrategyDetailResponse(StrategyResponse):
    versions: list[StrategyVersionResponse] = []

    @classmethod
    def from_summary(cls, summary: StrategySummary) -> StrategyDetailResponse:
        return cls(
            **cls.shared_fields(summary),
            versions=[
                StrategyVersionResponse.from_summary(version) for version in summary.versions
            ],
        )
