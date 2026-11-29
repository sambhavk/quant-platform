"""GET /api/metrics/summary (S-15.2)."""

from __future__ import annotations

from datetime import date

import httpx
import pytest

pytestmark = pytest.mark.integration

METRICS_SUMMARY = "/api/metrics/summary"
MARKET_DATA_SYNC = "/api/market-data/sync"


async def test_the_summary_counts_what_postgres_holds(
    client: httpx.AsyncClient, seeded_symbol: int, sessions: list[date]
) -> None:
    await client.post(
        MARKET_DATA_SYNC,
        json={
            "symbol_ids": [seeded_symbol],
            "start_date": sessions[0].isoformat(),
            "end_date": sessions[5].isoformat(),
        },
    )

    response = await client.get(METRICS_SUMMARY)

    assert response.status_code == 200
    body = response.json()
    assert body["symbols_total"] == 1
    assert body["bars_total"] == len(sessions)
    assert body["runs_total"] == 0
    assert body["failed_jobs_last_24h"] == 0
    assert body["jobs_by_status"]["queued"] == 1
    assert body["last_calendar_date"] == sessions[-1].isoformat()
    assert body["median_job_duration_seconds_by_type"] == {}
