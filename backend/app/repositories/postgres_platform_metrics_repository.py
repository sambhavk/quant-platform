"""PlatformMetricsRepository over Postgres (S-15.2)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import Float, cast, func, select
from sqlalchemy.orm import Session, sessionmaker

from app.constants.jobs import JOB_STATUS_FAILED, JOB_STATUS_SUCCEEDED
from app.models.api.platform_metrics_summary import PlatformMetricsSummary
from app.models.orm.backtest_run import BacktestRun
from app.models.orm.daily_bar import DailyBar
from app.models.orm.job import Job
from app.models.orm.symbol import Symbol
from app.models.orm.trading_day import TradingDay
from app.repositories.platform_metrics_repository import PlatformMetricsRepository

MEDIAN_FRACTION = 0.5


class PostgresPlatformMetricsRepository(PlatformMetricsRepository):
    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def summarize(self, failure_window_hours: int) -> PlatformMetricsSummary:
        since = datetime.now(UTC) - timedelta(hours=failure_window_hours)
        with self._session_factory() as session:
            return PlatformMetricsSummary(
                symbols_total=self._count(session, Symbol),
                bars_total=self._count(session, DailyBar),
                runs_total=self._count(session, BacktestRun),
                failed_jobs_last_24h=int(
                    session.execute(
                        select(func.count())
                        .select_from(Job)
                        .where(Job.status == JOB_STATUS_FAILED, Job.finished_at >= since)
                    ).scalar_one()
                ),
                last_calendar_date=session.execute(
                    select(func.max(TradingDay.trade_date))
                ).scalar_one(),
                jobs_by_status=self._jobs_by_status(session),
                median_job_duration_seconds_by_type=self._median_durations(session),
            )

    @staticmethod
    def _count(session: Session, entity: type[object]) -> int:
        return int(session.execute(select(func.count()).select_from(entity)).scalar_one())

    @staticmethod
    def _jobs_by_status(session: Session) -> dict[str, int]:
        rows = session.execute(select(Job.status, func.count()).group_by(Job.status)).all()
        return {str(status): int(total) for status, total in rows}

    @staticmethod
    def _median_durations(session: Session) -> dict[str, float]:
        seconds = func.extract("epoch", Job.finished_at - Job.started_at)
        median = func.percentile_cont(MEDIAN_FRACTION).within_group(cast(seconds, Float))
        rows = session.execute(
            select(Job.job_type, median)
            .where(Job.status == JOB_STATUS_SUCCEEDED, Job.started_at.is_not(None))
            .group_by(Job.job_type)
        ).all()
        return {str(job_type): float(value) for job_type, value in rows if value is not None}
