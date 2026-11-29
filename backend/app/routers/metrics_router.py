"""GET /api/metrics/summary (S-15.2).

The counters come from one repository read; this endpoint only projects them.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from app.constants.endpoints import METRICS_SUMMARY
from app.constants.metrics import FAILED_JOB_WINDOW_HOURS
from app.models.api.metrics_summary_response import MetricsSummaryResponse
from app.repositories.platform_metrics_repository import PlatformMetricsRepository
from app.routers.providers import get_platform_metrics_repository

router = APIRouter(tags=["metrics"])

InjectedPlatformMetrics = Annotated[
    PlatformMetricsRepository, Depends(get_platform_metrics_repository)
]


@router.get(METRICS_SUMMARY, response_model=MetricsSummaryResponse)
def read_metrics_summary(platform_metrics: InjectedPlatformMetrics) -> MetricsSummaryResponse:
    return MetricsSummaryResponse.from_summary(platform_metrics.summarize(FAILED_JOB_WINDOW_HOURS))
