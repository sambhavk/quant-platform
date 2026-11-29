"""What GET /api/metrics/summary returns (S-15.2)."""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, ConfigDict

from app.models.api.platform_metrics_summary import PlatformMetricsSummary


class MetricsSummaryResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    jobs_by_status: dict[str, int]
    median_job_duration_seconds_by_type: dict[str, float]
    symbols_total: int
    bars_total: int
    runs_total: int
    failed_jobs_last_24h: int
    last_calendar_date: date | None = None

    @classmethod
    def from_summary(cls, summary: PlatformMetricsSummary) -> MetricsSummaryResponse:
        return cls(
            jobs_by_status=summary.jobs_by_status,
            median_job_duration_seconds_by_type=summary.median_job_duration_seconds_by_type,
            symbols_total=summary.symbols_total,
            bars_total=summary.bars_total,
            runs_total=summary.runs_total,
            failed_jobs_last_24h=summary.failed_jobs_last_24h,
            last_calendar_date=summary.last_calendar_date,
        )
