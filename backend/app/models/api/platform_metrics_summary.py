"""The counters GET /api/metrics/summary serves (S-15.2).

Computed from Postgres rather than an external metrics backend, because R-1
forbids extra infrastructure.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date


@dataclass(frozen=True, slots=True)
class PlatformMetricsSummary:
    symbols_total: int
    bars_total: int
    runs_total: int
    failed_jobs_last_24h: int
    last_calendar_date: date | None = None
    jobs_by_status: dict[str, int] = field(default_factory=dict)
    median_job_duration_seconds_by_type: dict[str, float] = field(default_factory=dict)
