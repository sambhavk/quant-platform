"""The counters the metrics endpoint serves (S-15.2).

One repository rather than a counter on each table's own repository: the
summary is one read of the whole installation, and the endpoint must not
assemble it from seven calls.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from app.models.api.platform_metrics_summary import PlatformMetricsSummary


class PlatformMetricsRepository(ABC):
    @abstractmethod
    def summarize(self, failure_window_hours: int) -> PlatformMetricsSummary:
        """`failure_window_hours` bounds `failed_jobs_last_24h`, so the window
        is the caller's constant rather than this module's."""
